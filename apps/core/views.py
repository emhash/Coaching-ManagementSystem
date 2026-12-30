from django.http import FileResponse, Http404
from django.shortcuts import render


def private_file(field_file, inline=False):
    """Response for a file in private storage. Check permission before calling this."""
    if not field_file:
        raise Http404
    try:
        handle = field_file.open("rb")
    except FileNotFoundError as error:
        raise Http404 from error
    return FileResponse(handle, as_attachment=not inline, filename=field_file.name.rsplit("/", 1)[-1])


def permission_denied(request, exception=None):
    return render(request, "403.html", status=403)
