import csv

from django.http import HttpResponse


def _safe(value):
    """Stop spreadsheet programs from running a cell as a formula."""
    text = "" if value is None else str(value)
    return f"'{text}" if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def csv_response(filename, header, rows):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}.csv"'
    response.write("\ufeff")  # Excel needs the BOM to read Bangla
    writer = csv.writer(response)
    writer.writerow(header)
    writer.writerows([_safe(cell) for cell in row] for row in rows)
    return response
