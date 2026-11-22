"""Leitura bruta: (data, metadata); lote: (identifier, path, metadata, data).

Não converter números/datas, normalizar nomes ou deduplicar na extração.
As fixtures mantêm as larguras reais: 2 campos nos metadados e 19/20 na tabela.
"""

from unittest.mock import patch

import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from climatelab.exceptions.inmet_exception import NoInmetFilesFoundError


def test_metadata_preserves_all_eight_fields_as_strings(
    extractor, write_inmet, metadata_rows,
):
    data, metadata = extractor.inmet_dataframe(write_inmet())
    assert isinstance(data, pd.DataFrame)
    assert_frame_equal(metadata, pd.DataFrame(metadata_rows), check_dtype=False)
    assert all(isinstance(value, str) for value in metadata.to_numpy().flat)


def test_observations_match_independent_expected_values(
    extractor, write_inmet, columns, observation_rows,
):
    data, metadata = extractor.inmet_dataframe(write_inmet())
    expected = pd.DataFrame(observation_rows, columns=columns)
    # O nome do eixo não faz parte do contrato; rótulos, ordem e valores fazem.
    assert_frame_equal(data, expected, check_dtype=False, check_names=False)
    assert data.index.tolist() == [0, 1]
    assert metadata.shape == (8, 2)
    assert all(isinstance(value, str) for value in data.to_numpy().flat)
    assert not data.isna().any().any()


def test_latin1_accents_are_preserved(extractor, write_inmet):
    data, metadata = extractor.inmet_dataframe(write_inmet())
    assert metadata.iloc[2, 1] == "SÃO PAULO - MIRANTE"
    assert "PRECIPITAÇÃO TOTAL, HORÁRIO (mm)" in data.columns


def test_missing_measurements_are_not_replaced_with_zero(extractor, write_inmet):
    data, _ = extractor.inmet_dataframe(write_inmet())
    assert data.iloc[0, 2] == "0"
    assert data.iloc[1, 3] == ""
    assert data.iloc[1, 6] == ""


def test_accepts_a_row_without_any_measurements(extractor, write_inmet):
    path = write_inmet(rows=[["2024/01/01", "0000 UTC", *[""] * 18]])
    data, _ = extractor.inmet_dataframe(path)
    assert data.shape == (1, 20)
    assert (data.iloc[:, 2:] == "").all().all()


def test_accepts_header_without_the_trailing_empty_column(
    extractor, write_inmet, columns, observation_rows,
):
    path = write_inmet(header=columns[:-1], rows=[row[:-1] for row in observation_rows])
    data, metadata = extractor.inmet_dataframe(path)
    assert data.shape == (2, 19)
    assert metadata.shape == (8, 2)
    assert list(data.columns) == columns[:-1]
    assert data.iloc[1, 7] == "-2,5"


@pytest.mark.parametrize("literal", ["NA", "NULL", "N/A", "001", "  texto  "])
def test_preserves_literal_text_in_both_sections(
    extractor, write_inmet, metadata_rows, observation_rows, literal,
):
    metadata_rows[2][1] = literal
    observation_rows[0][7] = literal
    data, metadata = extractor.inmet_dataframe(
        write_inmet(metadata=metadata_rows, rows=observation_rows)
    )
    assert metadata.iloc[2, 1] == literal
    assert data.iloc[0, 7] == literal


def test_quoted_delimiter_in_metadata_is_preserved(extractor, write_inmet, metadata_rows):
    metadata_rows[2][1] = "ESTAÇÃO; TESTE"
    _, metadata = extractor.inmet_dataframe(write_inmet(metadata=metadata_rows))
    assert metadata.iloc[2, 1] == "ESTAÇÃO; TESTE"


def test_extract_does_not_transform_or_deduplicate_observations(
    extractor, write_inmet, observation_rows,
):
    row = observation_rows[0].copy()
    row[0] = "data ainda não convertida"
    row[7] = "999,9"
    data, _ = extractor.inmet_dataframe(write_inmet(rows=[row, row.copy()]))
    assert data.values.tolist() == [row, row]


@pytest.mark.parametrize("year", [2023, 2024, 2025])
def test_year_parameter_is_not_hardcoded(extractor_factory, write_inmet, year):
    path = write_inmet(year=year)
    identifier, actual_path, metadata, data = next(extractor_factory(year).inmet_dataframes())
    assert identifier == f"A702_{year}"
    assert actual_path == path
    assert metadata.shape == (8, 2)
    assert data["Data"].tolist() == [f"{year}/01/01"] * 2


def test_paths_keep_station_identifier_and_sorted_order(extractor_factory, write_inmet):
    last = write_inmet(station="A702")
    first = write_inmet(station="A001")
    assert list(extractor_factory(2024).inmet_paths()) == [("A001_2024", first), ("A702_2024", last)]


def test_station_name_can_contain_underscores(extractor_factory, write_inmet):
    path = write_inmet(name="INMET_SE_SP_A702_SAO_PAULO_MIRANTE_01-01-2024_A_31-12-2024.CSV")
    assert list(extractor_factory(2024).inmet_paths()) == [("A702_2024", path)]


def test_dataframe_iteration_returns_every_file(extractor_factory, write_inmet, observation_rows):
    last = write_inmet(station="A702", rows=observation_rows[:1])
    first = write_inmet(station="A001")
    results = list(extractor_factory(2024).inmet_dataframes())
    assert [(identifier, path) for identifier, path, _, _ in results] == [
        ("A001_2024", first), ("A702_2024", last),
    ]
    assert results[0][2].iloc[3, 1] == "A001"
    assert results[1][2].iloc[3, 1] == "A702"
    assert results[0][3]["Hora UTC"].tolist() == ["0000 UTC", "0100 UTC"]
    assert results[1][3]["Hora UTC"].tolist() == ["0000 UTC"]


def test_dataframes_are_read_only_as_the_iterator_is_consumed(extractor_factory, write_inmet):
    first = write_inmet(station="A001")
    last = write_inmet(station="A702")
    with patch.object(
        extractor_factory, "inmet_dataframe", autospec=True,
        side_effect=extractor_factory.inmet_dataframe,
    ) as read:
        extractor = extractor_factory(2024)
        iterator = extractor.inmet_dataframes()
        read.assert_not_called()
        next(iterator)
        read.assert_called_once_with(extractor, first)
        next(iterator)
        assert read.call_count == 2
        assert read.call_args.args == (extractor, last)
        with pytest.raises(StopIteration):
            next(iterator)


@pytest.mark.parametrize("method", ["inmet_paths", "inmet_dataframes"])
def test_empty_year_raises_when_iteration_starts(extractor_factory, inmet_root, method):
    (inmet_root / "2024").mkdir()
    iterator = getattr(extractor_factory(2024), method)()
    with pytest.raises(NoInmetFilesFoundError, match="2024"):
        next(iterator)


def test_missing_file_raises_file_not_found(extractor, tmp_path):
    with pytest.raises(FileNotFoundError):
        extractor.inmet_dataframe(tmp_path / "missing.CSV")


def test_directory_instead_of_csv_raises_is_a_directory(extractor, tmp_path):
    with pytest.raises(IsADirectoryError):
        extractor.inmet_dataframe(tmp_path)
