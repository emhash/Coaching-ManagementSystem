"""Notices, messages, leave and feedback."""
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from attendance.models import AbsenceNote
from core.text import to_bn_digits
from users.models import ApplyForLeave, MessageForStudent, MessageForTeacher, StudetFeedback
from website.models import Announcement

from ...forms import AnnouncementForm, SendMessageForm
from .tools import chosen, delete_row, need, pages


def notice_page(request):
    if request.POST.get('action') == 'delete':
        return delete_row(request, Announcement, 'website.delete_announcement', "নোটিশটি মুছে ফেলা হয়েছে।")
    old = chosen(request, 'edit', Announcement.objects.all())
    form = AnnouncementForm(request.POST or None, instance=old)
    if request.method == 'POST':
        need(request, 'website.change_announcement' if old else 'website.add_announcement')
        if form.is_valid():
            form.save()
            messages.success(request, "নোটিশ সেভ হয়েছে।")
            return redirect('office', 'notices')
    return render(request, 'office/notices.html', {
        'form': form, 'old': old, 'page': pages(request, Announcement.objects.all()), 'today': timezone.localdate(),
    })


def message_page(request):
    form = SendMessageForm(request.POST or None, initial={'student': request.GET.get('student')})
    if form.is_valid():
        if form.cleaned_data['teacher']:
            need(request, 'users.add_messageforteacher')
        messages.success(request, f"{to_bn_digits(form.save())} জনের কাছে বার্তা পৌঁছেছে।")
        return redirect(request.path)
    sent = [*MessageForStudent.objects.select_related('message_for').order_by('-upload_at')[:20],
            *MessageForTeacher.objects.select_related('message_for').order_by('-upload_at')[:20]]
    return render(request, 'office/messages.html', {
        'form': form, 'sent': sorted(sent, key=lambda m: m.upload_at, reverse=True)[:20],
    })


def leave_page(request):
    if request.method == 'POST':
        if request.POST.get('action') == 'seen':
            need(request, 'attendance.change_absencenote')
            AbsenceNote.objects.filter(pk=request.POST.get('id')).update(is_seen=True)
        else:
            need(request, 'users.change_applyforleave')
            leave = get_object_or_404(ApplyForLeave, pk=request.POST.get('id'))
            if request.POST.get('action') in ('approved', 'rejected'):
                leave.status = request.POST['action']
                leave.save(update_fields=['status', 'updated_at'])
                MessageForTeacher.objects.create(
                    message_for=leave.teacher, headline=f"আপনার ছুটির আবেদন {leave.get_status_display()} হয়েছে: "
                    f"{leave.reason_for_apply}"[:250],
                )
                messages.success(request, f"{leave.teacher} কে জানানো হয়েছে।")
        return redirect(request.path)
    return render(request, 'office/leaves.html', {
        'leaves': ApplyForLeave.objects.select_related('teacher')[:40],
        'notes': AbsenceNote.objects.select_related('student__class_subjects').order_by('is_seen', '-from_date')[:40],
    })


def feedback_page(request):
    if request.method == 'POST':
        need(request, 'users.change_studetfeedback')
        feedback = get_object_or_404(StudetFeedback, pk=request.POST.get('id'), may_publish=True)
        feedback.show_on_website = not feedback.show_on_website
        feedback.save(update_fields=['show_on_website'])
        messages.success(request, "ওয়েবসাইটে দেখাবে।" if feedback.show_on_website else "ওয়েবসাইট থেকে সরানো হয়েছে।")
        return redirect(request.path)
    return render(request, 'office/feedback.html', {
        'page': pages(request, StudetFeedback.objects.select_related('student__class_subjects').order_by('-pk')),
    })
