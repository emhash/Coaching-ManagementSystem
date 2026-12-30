"""List, search, filter, CSV, create, edit and delete screens from one small class.

    class SubjectCrud(Crud):
        model = Subject
        form_class = SubjectForm
        access_mixin = ManagerRequiredMixin
        namespace = "dashboard"
        columns = [Column("বিষয়", "name")]
        search_fields = ["name"]

    urlpatterns = [*SubjectCrud.urls()]      # subject_list, subject_create, ...

Override ``get_queryset`` to limit rows to their owner; the edit and delete screens use
the same queryset, so a user can never reach a row that the list would not show.
"""
from dataclasses import dataclass, field
from datetime import date, datetime

from django.contrib import messages
from django.db.models import ProtectedError, Q
from django.shortcuts import redirect
from django.urls import path, reverse
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .exports import csv_response


@dataclass
class Column:
    label: str
    source: object  # attribute path ("batch.name") or a function of the row
    kind: str = "text"  # text | money | date | datetime | bool | badge

    def value(self, row):
        if callable(self.source):
            return self.source(row)
        value = row
        for part in self.source.split("."):
            value = getattr(value, part, None)
            if callable(value):
                value = value()
            if value is None:
                return None
        return value

    def export(self, row):
        value = self.value(row)
        if self.kind == "badge" and value:
            return value[1]
        if isinstance(value, bool):
            return "হ্যাঁ" if value else "না"
        if isinstance(value, datetime):
            return timezone.localtime(value).strftime("%Y-%m-%d %H:%M")
        if isinstance(value, date):
            return value.isoformat()
        return value


@dataclass
class Filter:
    label: str
    param: str  # both the query string name and the ORM lookup
    choices: object  # list of pairs, or a function returning one


@dataclass
class RowAction:
    label: str
    url_name: str
    icon: str = "eye"

    def url(self, row):
        return reverse(self.url_name, args=[row.pk])


@dataclass
class ListLink:
    label: str
    url_name: str
    icon: str = "plus"
    extra: dict = field(default_factory=dict)


class _CrudViewMixin:
    crud = None

    def get_queryset(self):
        return self.crud.get_queryset(self.request)

    def get_context_data(self, **kwargs):
        return super().get_context_data(crud=self.crud, list_url=self.crud.reverse("list"), **kwargs)


class _FormMixin(_CrudViewMixin):
    template_name = "crud/form.html"

    def get_form_class(self):
        return self.crud.form_class

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), **self.crud.get_form_kwargs(self.request)}

    def form_valid(self, form):
        self.crud.before_save(self.request, form.instance)
        self.object = form.save()
        self.crud.after_save(self.request, self.object)
        messages.success(self.request, f"{self.crud.title_single} সংরক্ষণ হয়েছে।")
        return redirect(self.crud.success_url(self.object))


class CrudListView(_CrudViewMixin, ListView):
    template_name = "crud/list.html"
    context_object_name = "rows"

    def get_paginate_by(self, queryset):
        return self.crud.page_size

    def get_queryset(self):
        queryset = super().get_queryset()
        query = self.request.GET.get("q", "").strip()
        if query and self.crud.search_fields:
            condition = Q()
            for name in self.crud.search_fields:
                condition |= Q(**{f"{name}__icontains": query})
            queryset = queryset.filter(condition).distinct()
        for item in self.filters:
            if item["value"]:
                queryset = queryset.filter(**{item["param"]: item["value"]})
        return queryset

    @property
    def filters(self):
        """Only values that are real choices are used, so a hand-edited URL cannot crash the ORM."""
        result = []
        for item in self.crud.filters:
            choices = [(str(v), t) for v, t in (item.choices() if callable(item.choices) else item.choices)]
            value = self.request.GET.get(item.param, "")
            result.append({
                "label": item.label,
                "param": item.param,
                "choices": choices,
                "value": value if value in dict(choices) else "",
            })
        return result

    def get(self, request, *args, **kwargs):
        if request.GET.get("export") == "csv":
            columns = self.crud.columns
            return csv_response(
                self.crud.name,
                [c.label for c in columns],
                ([c.export(row) for c in columns] for row in self.get_queryset()),
            )
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        crud = self.crud
        params = self.request.GET.copy()
        params.pop("page", None)
        params.pop("export", None)
        context.update(
            title=crud.title,
            filters=self.filters,
            query=self.request.GET.get("q", ""),
            querystring=params.urlencode(),
            create_url=crud.reverse("create") if crud.can_create else None,
            table=[
                {
                    "cells": [{"label": c.label, "kind": c.kind, "value": c.value(row)} for c in crud.columns],
                    "actions": [{"label": a.label, "icon": a.icon, "url": a.url(row)} for a in crud.row_actions],
                    "edit_url": crud.reverse("update", row.pk) if crud.can_update else None,
                    "delete_url": crud.reverse("delete", row.pk) if crud.can_delete else None,
                }
                for row in context["rows"]
            ],
        )
        return context


class CrudCreateView(_FormMixin, CreateView):
    def get_initial(self):
        names = self.crud.form_class.base_fields
        return {k: v for k, v in self.request.GET.items() if k in names}

    def get_context_data(self, **kwargs):
        return super().get_context_data(title=f"নতুন {self.crud.title_single}", **kwargs)


class CrudUpdateView(_FormMixin, UpdateView):
    def get_context_data(self, **kwargs):
        return super().get_context_data(title=f"{self.crud.title_single} সম্পাদনা", **kwargs)


class CrudDeleteView(_CrudViewMixin, DeleteView):
    template_name = "crud/confirm_delete.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(title=f"{self.crud.title_single} মুছবেন?", **kwargs)

    def form_valid(self, form):
        try:
            self.crud.delete(self.object)
            messages.success(self.request, f"{self.crud.title_single} মুছে ফেলা হয়েছে।")
        except ProtectedError:
            messages.error(
                self.request, "এটি মোছা যাচ্ছে না, কারণ অন্য তথ্য এর সাথে যুক্ত আছে। আগে সেগুলো সরান।"
            )
        return redirect(self.crud.reverse("list"))


class Crud:
    model = None
    form_class = None
    access_mixin = None
    namespace = ""
    name = ""  # URL name prefix; defaults to the model name
    route = ""  # URL folder; defaults to the plural-ish model name
    title = ""
    title_single = ""
    help_text = ""
    empty_text = "এখনো কিছু যোগ করা হয়নি।"
    columns = ()
    search_fields = ()
    filters = ()
    row_actions = ()
    list_links = ()
    page_size = 20
    can_create = can_update = can_delete = True

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if cls.model:
            cls.name = cls.__dict__.get("name") or cls.model._meta.model_name
            cls.route = cls.__dict__.get("route") or cls.name
            cls.title_single = cls.title_single or str(cls.model._meta.verbose_name)
            cls.title = cls.title or str(cls.model._meta.verbose_name_plural)

    # hooks -----------------------------------------------------------------
    @classmethod
    def get_queryset(cls, request):
        return cls.model._default_manager.all()

    @classmethod
    def get_form_kwargs(cls, request):
        return {}

    @classmethod
    def before_save(cls, request, instance):
        """Set owner fields here."""

    @classmethod
    def after_save(cls, request, instance):
        """Follow-up work once the row and its many-to-many links are stored."""

    @classmethod
    def delete(cls, instance):
        instance.delete()

    @classmethod
    def success_url(cls, instance):
        return cls.reverse("list")

    # wiring ----------------------------------------------------------------
    @classmethod
    def reverse(cls, action, *args):
        prefix = f"{cls.namespace}:" if cls.namespace else ""
        return reverse(f"{prefix}{cls.name}_{action}", args=args)

    @classmethod
    def _view(cls, base):
        return type(f"{cls.__name__}{base.__name__}", (cls.access_mixin, base), {"crud": cls}).as_view()

    @classmethod
    def urls(cls):
        patterns = [path(f"{cls.route}/", cls._view(CrudListView), name=f"{cls.name}_list")]
        if cls.can_create:
            patterns.append(path(f"{cls.route}/new/", cls._view(CrudCreateView), name=f"{cls.name}_create"))
        if cls.can_update:
            patterns.append(path(f"{cls.route}/<int:pk>/edit/", cls._view(CrudUpdateView), name=f"{cls.name}_update"))
        if cls.can_delete:
            patterns.append(path(f"{cls.route}/<int:pk>/delete/", cls._view(CrudDeleteView), name=f"{cls.name}_delete"))
        return patterns
