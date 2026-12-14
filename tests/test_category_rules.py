"""Pruebas de unidad de core.category_rules.would_create_cycle."""
from core.category_rules import would_create_cycle


def test_no_parent_is_fine():
    assert would_create_cycle(1, None, {1: None}) is False


def test_own_parent_is_a_cycle():
    assert would_create_cycle(1, 1, {1: None}) is True


def test_moving_under_a_descendant_is_a_cycle():
    assert would_create_cycle(1, 3, {1: None, 2: 1, 3: 2}) is True


def test_moving_under_an_unrelated_category_is_fine():
    assert would_create_cycle(1, 2, {1: None, 2: None}) is False


def test_existing_loop_in_data_terminates():
    assert would_create_cycle(3, 1, {1: 2, 2: 1, 3: None}) is False
