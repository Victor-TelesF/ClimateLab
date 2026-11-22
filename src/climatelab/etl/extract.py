import csv
import logging
import re
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

from climatelab.exceptions.inmet_exception import (
    EmptyInmetFileError,
    InmetYearMismatchError,
    InvalidInmetCsvStructureError,
    InvalidInmetDateError,
    InvalidInmetDateRangeError,
    InvalidInmetFilenameError,
    NoInmetFilesFoundError,
)
from climatelab.utils.data_paths import DataPaths

logger = logging.getLogger(__name__)


class ExtractInmet:
    def __init__(self, year: int) -> None:
        self._data_paths = DataPaths()
        self._year = year
        self._paths = self._data_paths.csv_paths(year)

    @property
    def data_paths(self) -> DataPaths:
        return self._data_paths

    @property
    def paths(self) -> list[Path]:
        return self._paths

    @property
    def year(self) -> int:
        return self._year

    def _validate_filename(self, file: Path) -> str:
        pattern = re.compile(
            r"INMET_[A-Z]{1,2}_[A-Z]{2}_"
            r"(?P<station_code>[A-Z][0-9]{3})_.+_"
            r"(?P<start_date>[0-9]{2}-[0-9]{2}-[0-9]{4})_A_"
            r"(?P<end_date>[0-9]{2}-[0-9]{2}-[0-9]{4})"
        )
        match = pattern.fullmatch(file.stem)
        if not match:
            raise InvalidInmetFilenameError(
                f"Nome de arquivo não segue o padrão esperado: {file.name}"
            )

        date_format = "%d-%m-%Y"
        try:
            start_date = datetime.strptime(match["start_date"], date_format)
            end_date = datetime.strptime(match["end_date"], date_format)
        except ValueError as error:
            raise InvalidInmetDateError(
                f"Data inválida no nome do arquivo: {file.name}"
            ) from error

        if start_date > end_date:
            raise InvalidInmetDateRangeError(
                f"Data inicial maior que a final: {file.name}"
            )

        file_year = end_date.year
        if file_year != self.year:
            raise InmetYearMismatchError(
                f"Ano do arquivo ({file_year}) diferente do solicitado "
                f"({self.year}): {file.name}"
            )

        return f"{match['station_code']}_{file_year}"

    def inmet_paths(self) -> Iterator[tuple[str, Path]]:
        if not self.paths:
            raise NoInmetFilesFoundError(
                f"Nenhum CSV disponível para {self.year}"
            )

        for file in self.paths:
            try:
                identifier = self._validate_filename(file)
            except (
                InvalidInmetFilenameError,
                InvalidInmetDateRangeError,
                InvalidInmetDateError,
                InmetYearMismatchError,
            ) as error:
                logger.warning(
                    "Arquivo ignorado | arquivo=%s | erro=%s | motivo=%s",
                    file.name,
                    type(error).__name__,
                    error,
                )
                continue
            yield identifier, file

    def iter_file_records(
        self,
    ) -> Iterator[
        tuple[str, Path, list[list[str]], list[str], list[list[str]]]
    ]:
        """Yield identifier, path, metadata, header and observations per file."""
        for identifier, file in self.inmet_paths():
            try:
                metadata, header, observations = self.read_inmet_csv(file)
            except (
                EmptyInmetFileError,
                InvalidInmetCsvStructureError,
                FileNotFoundError,
                IsADirectoryError,
                PermissionError,
            ) as error:
                logger.warning(
                    "Arquivo ignorado | arquivo=%s | erro=%s | motivo=%s",
                    file.name,
                    type(error).__name__,
                    error,
                )
                continue
            yield identifier, file, metadata, header, observations

    def read_inmet_csv(
        self, file: Path
    ) -> tuple[list[list[str]], list[str], list[list[str]]]:
        """Read raw metadata, the observation header and observation rows."""
        with file.open(encoding="latin1", newline="") as stream:
            reader = csv.reader(stream, delimiter=";", strict=True)
            try:
                metadata = []
                for _ in range(8):
                    row = next(reader, None)
                    if not row:
                        raise EmptyInmetFileError(
                            f"Metadados incompletos: {file.name}"
                        )
                    metadata.append(row)

                header = next(reader, None)
                if not header:
                    raise EmptyInmetFileError(f"Cabeçalho vazio: {file.name}")
                if len(header) != 20:
                    raise InvalidInmetCsvStructureError(
                        f"Quantidade inesperada de colunas: {file.name}"
                    )

                time_headers = {
                    ("Data", "Hora UTC"),
                    ("DATA (YYYY-MM-DD)", "HORA (UTC)"),
                }
                if tuple(header[:2]) not in time_headers:
                    raise InvalidInmetCsvStructureError(
                        f"Cabeçalho desconhecido: {file.name}"
                    )

                observations = list(reader)
            except csv.Error as error:
                raise InvalidInmetCsvStructureError(
                    f"Estrutura CSV inválida: {file.name}"
                ) from error

        if not observations:
            raise EmptyInmetFileError(f"Arquivo sem observações: {file.name}")

        invalid_widths = [
            (record_number, len(row))
            for record_number, row in enumerate(observations, start=10)
            if len(row) != len(header)
        ]
        if invalid_widths:
            raise InvalidInmetCsvStructureError(
                f"Arquivo {file.name} contém {len(invalid_widths)} "
                f"observações com quantidade incorreta de campos. "
                f"Registros: {invalid_widths[:5]}"
            )

        return metadata, header, observations
