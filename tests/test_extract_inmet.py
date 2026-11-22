"""Leitura bruta do CSV e iteração por arquivo."""

from unittest.mock import patch

import pytest

from climatelab.exceptions.inmet_exception import (
    InvalidInmetCsvStructureError,
    NoInmetFilesFoundError,
)


def test_metadata_preserves_all_eight_fields_as_strings(
    extractor, write_inmet, metadata_rows,
):
    metadata, _, _ = extractor.read_inmet_csv(write_inmet())
    assert metadata == metadata_rows


def test_observations_match_independent_expected_values(
    extractor, write_inmet, columns, observation_rows,
):
    _, header, observations = extractor.read_inmet_csv(write_inmet())
    assert header == columns
    assert observations == observation_rows


def test_latin1_accents_are_preserved(extractor, write_inmet):
    metadata, header, _ = extractor.read_inmet_csv(write_inmet())
    assert metadata[2][1] == "SÃO PAULO - MIRANTE"
    assert "PRECIPITAÇÃO TOTAL, HORÁRIO (mm)" in header


def test_missing_measurements_are_not_replaced_with_zero(extractor, write_inmet):
    _, _, observations = extractor.read_inmet_csv(write_inmet())
    assert observations[0][2] == "0"
    assert observations[1][3] == ""
    assert observations[1][6] == ""


def test_accepts_a_row_without_any_measurements(extractor, write_inmet):
    row = ["2024/01/01", "0000 UTC", *[""] * 18]
    _, _, observations = extractor.read_inmet_csv(write_inmet(rows=[row]))
    assert observations == [row]


def test_rejects_header_without_the_twentieth_field(
    extractor, write_inmet, columns, observation_rows,
):
    path = write_inmet(header=columns[:-1], rows=[row[:-1] for row in observation_rows])
    with pytest.raises(InvalidInmetCsvStructureError, match="colunas"):
        extractor.read_inmet_csv(path)


@pytest.mark.parametrize("literal", ["NA", "NULL", "N/A", "001", "  texto  ", "-9999"])
def test_preserves_literal_text_in_both_sections(
    extractor, write_inmet, metadata_rows, observation_rows, literal,
):
    metadata_rows[2][1] = literal
    observation_rows[0][7] = literal
    metadata, _, observations = extractor.read_inmet_csv(
        write_inmet(metadata=metadata_rows, rows=observation_rows)
    )
    assert metadata[2][1] == literal
    assert observations[0][7] == literal


def test_quoted_delimiter_in_metadata_is_preserved(extractor, write_inmet, metadata_rows):
    metadata_rows[2][1] = "ESTAÇÃO; TESTE"
    metadata, _, _ = extractor.read_inmet_csv(write_inmet(metadata=metadata_rows))
    assert metadata[2][1] == "ESTAÇÃO; TESTE"


def test_extract_does_not_transform_or_deduplicate_observations(
    extractor, write_inmet, observation_rows,
):
    row = observation_rows[0].copy()
    row[0] = "data ainda não convertida"
    row[7] = "999,9"
    _, _, observations = extractor.read_inmet_csv(write_inmet(rows=[row, row.copy()]))
    assert observations == [row, row]


@pytest.mark.parametrize("year", [2023, 2024, 2025])
def test_year_parameter_is_not_hardcoded(
    extractor_factory, write_inmet, metadata_rows, columns, observation_rows, year,
):
    path = write_inmet(year=year)
    for row in observation_rows:
        row[0] = f"{year}/01/01"
    assert list(extractor_factory(year).iter_file_records()) == [
        (f"A702_{year}", path, metadata_rows, columns, observation_rows)
    ]


def test_paths_keep_station_identifier_and_sorted_order(extractor_factory, write_inmet):
    last = write_inmet(station="A702")
    first = write_inmet(station="A001")
    assert list(extractor_factory(2024).inmet_paths()) == [
        ("A001_2024", first), ("A702_2024", last),
    ]


def test_station_name_can_contain_underscores(extractor_factory, write_inmet):
    path = write_inmet(name="INMET_SE_SP_A702_SAO_PAULO_MIRANTE_01-01-2024_A_31-12-2024.CSV")
    assert list(extractor_factory(2024).inmet_paths()) == [("A702_2024", path)]


def test_file_iteration_returns_every_file(
    extractor_factory, write_inmet, metadata_rows, columns, observation_rows,
):
    last = write_inmet(station="A702", rows=observation_rows[:1])
    first = write_inmet(station="A001")
    first_metadata = [row.copy() for row in metadata_rows]
    first_metadata[3][1] = "A001"
    assert list(extractor_factory(2024).iter_file_records()) == [
        ("A001_2024", first, first_metadata, columns, observation_rows),
        ("A702_2024", last, metadata_rows, columns, observation_rows[:1]),
    ]


def test_files_are_read_only_as_the_iterator_is_consumed(extractor_factory, write_inmet):
    first = write_inmet(station="A001")
    last = write_inmet(station="A702")
    with patch.object(
        extractor_factory, "read_inmet_csv", autospec=True,
        side_effect=extractor_factory.read_inmet_csv,
    ) as read:
        extractor = extractor_factory(2024)
        iterator = extractor.iter_file_records()
        read.assert_not_called()
        next(iterator)
        read.assert_called_once_with(extractor, first)
        next(iterator)
        assert read.call_count == 2
        assert read.call_args.args == (extractor, last)
        with pytest.raises(StopIteration):
            next(iterator)


@pytest.mark.parametrize("method", ["inmet_paths", "iter_file_records"])
def test_empty_year_raises_when_iteration_starts(extractor_factory, inmet_root, method):
    (inmet_root / "2024").mkdir()
    iterator = getattr(extractor_factory(2024), method)()
    with pytest.raises(NoInmetFilesFoundError, match="2024"):
        next(iterator)


def test_missing_file_raises_file_not_found(extractor, tmp_path):
    with pytest.raises(FileNotFoundError):
        extractor.read_inmet_csv(tmp_path / "missing.CSV")


def test_directory_instead_of_csv_raises_is_a_directory(extractor, tmp_path):
    with pytest.raises(IsADirectoryError):
        extractor.read_inmet_csv(tmp_path)
