# do not pre-load

from docassemble.base import functions
import pandas as pd
import pytest
from .test_helpers import ContextForTests, set_thread_package, ExitStack

from .al_courts import ALCourtLoader


@pytest.fixture(autouse=True)
def thread_fixture():
    return ContextForTests("docassemble.AssemblyLine").__enter__()


@pytest.fixture
def courts(monkeypatch, thread_fixture):
    stack = ExitStack()
    set_thread_package(stack, "docassemble.AssemblyLine")
    frame = pd.DataFrame(
        {
            "name": ["North Court", "South Court", "Other Court"],
            "department": ["District", "District", "Superior"],
            "division_abbr": ["N", "S", "N"],
            "address_county": ["Essex", "Essex", "Middlesex"],
        },
        index=[4, 8, 12],
    )
    loader = ALCourtLoader("courts", filename="courts.xlsx")
    monkeypatch.setattr(loader, "_load_courts", lambda: frame)
    return loader, frame


def test_multiple_columns_match_the_same_court(courts):
    loader, _ = courts
    assert loader.filter_courts(
        filters={"division_abbr": "N", "address_county": "Essex"}
    ) == [(4, "North Court")]


def test_filters_combine_with_legacy_department_and_search(courts):
    loader, frame = courts
    assert loader.filter_courts(
        "District",
        filters={"division_abbr": ["N", "S"]},
        search_string="south",
        search_columns="name",
    ) == [(8, "South Court")]
    assert "__search_col" not in frame.columns


def test_empty_filter_list_matches_no_courts(courts):
    loader, _ = courts
    assert loader.filter_courts(filters={"division_abbr": []}) == []


def test_existing_single_column_and_unfiltered_calls(courts):
    loader, _ = courts
    assert loader.filter_courts("Superior") == [(12, "Other Court")]
    assert len(loader.filter_courts(None)) == 3


@pytest.mark.parametrize(
    "filters",
    [
        {"division_abbr": []},
        {"division_abbr": "missing"},
        {"division_abbr": "N", "address_county": "missing"},
    ],
)
@pytest.mark.parametrize("search_columns", ["name", ["name", "department"]])
def test_no_matches_with_search(courts, filters, search_columns, thread_fixture):
    loader, frame = courts
    assert (
        loader.filter_courts(
            filters=filters, search_string="court", search_columns=search_columns
        )
        == []
    )
    assert "__search_col" not in frame.columns


def test_search_without_filters_does_not_mutate_source(courts):
    loader, frame = courts
    original = frame.copy(deep=True)
    assert loader.filter_courts(
        search_string="court", search_columns=["name", "department"]
    ) == list(frame["name"].items())
    pd.testing.assert_frame_equal(frame, original)


def test_as_court_loads_general_attributes_and_strips_column_names(courts, monkeypatch):
    loader, _ = courts
    frame = pd.DataFrame(
        {
            "name": ["North Court", "South Court"],
            " description ": ["Handles civil filings", None],
            "address_city": ["Salem", "Boston"],
        },
        index=[1, 2],
    )
    monkeypatch.setattr(loader, "_load_courts", lambda: frame)

    north = loader.as_court("north_court", 1)
    assert north.description == "Handles civil filings"
    assert north.address.city == "Salem"
    assert "Handles civil filings" in north.short_description()

    south = loader.as_court("south_court", 2)
    assert not hasattr(south, "description")
    assert "South Court" in south.short_description()
