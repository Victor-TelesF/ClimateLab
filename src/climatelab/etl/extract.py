from pathlib import Path
from typing import Iterator
from datetime import datetime
import re
import csv

import logging
from climatelab.utils.data_paths import DataPaths
from climatelab.exceptions.inmet_exception import (
    EmptyInmetFileError, InvalidInmetFilenameError, 
    InmetYearMismatchError, InvalidInmetSchemaError,
    InvalidInmetCsvStructureError, DuplicateInmetStationYearError,
    InvalidInmetDateError, InvalidInmetDateRangeError, NoInmetFilesFoundError
    )


logger = logging.getLogger(__name__)

class ExtractInmet:

    def __init__(self, year: int):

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
            r"^INMET_(?P<nome>[A-Z]{1,2}_[A-Z]{2})_"
            r"(?P<station>[A-Z][0-9]{3})_"
            r".+_"
            r"(?P<data_inicial>[0-9]{2}-[0-9]{2}-[0-9]{4})"
            r"_A_"
            r"(?P<data_final>[0-9]{2}-[0-9]{2}-[0-9]{4})"
        )

        match = pattern.fullmatch(file.stem)
        if not match:
            raise InvalidInmetFilenameError(
                f"Nome de arquivo não segue o padrão esperado: {file.name}"
            )

        nome_regiao = match.group("nome")
        code_station = match.group("station")
        data_inicial_str = match.group("data_inicial")
        data_final_str = match.group("data_final")
        
        formato = "%d-%m-%Y"
        try:
            data_inicial = datetime.strptime(data_inicial_str, formato)
            data_final = datetime.strptime(data_final_str, formato)
        except ValueError as e:
            raise InvalidInmetDateError(
                f"Data inválida no nome do arquivo: {file.name}"
            ) from e

        if data_inicial > data_final:
            raise InvalidInmetDateRangeError(
                f"Data inicial maior que a final: {file.name}"
            )

        file_year = data_final.year
        if file_year != self.year:
            raise InmetYearMismatchError(
                f"Ano do arquivo ({file_year}) diferente do solicitado ({self.year}): {file.name}"
            )

        return f"{code_station}_{file_year}"


    def inmet_paths(self) -> Iterator[tuple[str, Path]]:
        files = self.paths
        if not files:
            raise NoInmetFilesFoundError(
            f"Nenhum CSV disponível para {self.year}"
        )
        
        for file in files:
            try:
                identifier = self._validate_filename(file)
                
            except (
                InvalidInmetFilenameError,
                InvalidInmetDateRangeError,
                InvalidInmetDateError,
                InmetYearMismatchError
            ) as error:
                logger.warning(
                    "Arquivo ignorado | arquivo=%s | erro=%s | motivo=%s", 
                    file.name,
                    type(error).__name__,
                    error
                    )
                continue
                
            yield identifier, file


    def inmet_data(self):
        directory = self.inmet_paths()
        for identifier, file in directory:

            try:
                metadata, header, data = self.validar_csv(file)
            except (
                EmptyInmetFileError,InvalidInmetCsvStructureError
            ) as error:
                logger.warning(
                    "Arquivo ignorado | arquivo=%s | erro=%s | motivo=%s", 
                    file.name,
                    type(error).__name__,
                    error
                    )
                continue

            yield identifier, file, metadata,header, data

        
    
    
    def validar_csv(self, file: Path) ->  tuple[
        list[list[str]],
        list[str],
        list[list[str]]]:
        
        try:

            with file.open(mode="r", encoding="latin1",newline="") as f:
                reader = csv.reader(f, delimiter=";")
                metadata = [next(reader, None) for _ in range(8)]

                if any(not row for row in metadata):
                    raise EmptyInmetFileError(
                        f"Metadados incompletos: {file.name}"
                    )

                header = next(reader, None)

                if not header:
                    raise EmptyInmetFileError(f"cabecalho vazio: {file.name}")

                if len(header) != 20:
                    raise  InvalidInmetCsvStructureError(
                        f"Quantidade inesperada de colunas: {file.name}"
                    )

                data = list(reader)

                
                
                cabecalhos_aceitos = {
                    ("Data", "Hora UTC"),
                    ("DATA (YYYY-MM-DD)", "HORA (UTC)")
                }

                if tuple(header[:2]) not in cabecalhos_aceitos:
                    raise InvalidInmetCsvStructureError(
                        f"Cabeçalho desconhecido: {file.name}"
                    )

                if not data:
                    raise EmptyInmetFileError(
                        f"Arquivo sem observações: {file.name}"
        )
                
                invalidas = [
                    (index, len(row)) 
                    for index, row in enumerate(data, start=10)
                    if len(row) != len(header)]

                if invalidas:
                    raise InvalidInmetCsvStructureError(
                        f"Arquivo {file.name} contém "
                        f"{len(invalidas)} observações inconsistentes. "
                        f"Linhas: {invalidas[:5]}"

        )

        except csv.Error as e:
            raise InvalidInmetCsvStructureError(f"Estrutura csv inválida: {file.name}") from e

        return metadata, header, data