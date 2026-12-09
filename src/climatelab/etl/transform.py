import polars as pl
from collections.abc import Iterator

from ..models import InmetFileRecord, TransformedFile
from ..utils.column_names import Col


class InmetTransform:
    def __init__(self, data_iterator: Iterator[InmetFileRecord]): 
        self._data_iterator = data_iterator

    def padronizar_colunas(self) -> Iterator[TransformedFile]:

        RENAME_MAP = {
            "DATA (YYYY-MM-DD)": Col.date,
            "HORA (UTC)": Col.time_utc,
            "RADIACAO GLOBAL (KJ/m²)": Col.radiation,
        }

        datas = self._data_iterator
        for data in datas:

            df = pl.DataFrame(data.rows, schema=data.header, orient="row").drop("column_19")

            padrao = {
                antigo: novo 
                for antigo, novo in RENAME_MAP.items() 
                if antigo in df.columns
                }

            yield TransformedFile(
                            file_id=data.file_id,
                            path=data.path,
                            metadata=data.metadata,
                            data=df.rename(padrao)
                        )






