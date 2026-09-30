"""Small streaming CSV response helpers for analytics representations."""

import csv
from collections.abc import Iterable, Sequence

from django.http import StreamingHttpResponse
from django.utils.http import content_disposition_header


class _CsvEcho:
    def write(self, value: str) -> str:
        return value


def csv_download(*, filename: str, columns: Sequence[str], rows: Iterable[Sequence[object]]):
    writer = csv.writer(_CsvEcho(), quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")

    def content():
        yield writer.writerow(columns)
        for row in rows:
            yield writer.writerow(row)

    response = StreamingHttpResponse(content(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = content_disposition_header(True, filename)
    return response


def serializer_rows(serializer_class, rows, *, columns: Sequence[str]):
    for row in rows:
        serialized = serializer_class(row).data
        yield [serialized[column] for column in columns]


def metric_rows(data: dict, *, metrics: Sequence[str]):
    for metric in metrics:
        yield [metric, data[metric]]
