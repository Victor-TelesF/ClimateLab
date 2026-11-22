"""Diagnóstico do parser, separado do contrato de aceitação do ExtractInmet.

Este teste documenta a incompatibilidade; os testes funcionais continuam
exigindo que o extrator aceite o mesmo CSV, sem mock nem padding de metadados.
"""

import csv

import pandas as pd
import pytest


def test_header_none_cannot_read_the_two_inmet_sections_as_one_table(
    write_inmet, metadata_rows, columns, observation_rows,
):
    path = write_inmet()
    with path.open(encoding="latin1", newline="") as stream:
        records = list(csv.reader(stream, delimiter=";"))
    assert [len(row) for row in records] == [2] * 8 + [20] * 3
    assert records == [*metadata_rows, columns, *observation_rows]

    with pytest.raises(pd.errors.ParserError):
        pd.read_csv(path, sep=";", header=None, encoding="latin1", dtype=str, keep_default_na=False)

    # Controle: a tabela é válida quando lida sem os oito pares de metadados.
    data = pd.read_csv(path, sep=";", skiprows=8, encoding="latin1", dtype=str, keep_default_na=False)
    assert data.values.tolist() == observation_rows


def test_pandas_alone_does_not_validate_short_rows(write_inmet, observation_rows):
    observation_rows[1].pop(-2)
    path = write_inmet(rows=observation_rows)
    data = pd.read_csv(path, sep=";", skiprows=8, encoding="latin1", dtype=str, keep_default_na=False)
    assert data.shape == (2, 20)
    # Uma linha truncada pode ser aceita: ausência de ParserError não valida largura.
    assert data.iloc[1, -1] == ""
