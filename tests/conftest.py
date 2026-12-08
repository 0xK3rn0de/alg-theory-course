"""Общие фикстуры pytest для тестов ядра и API."""
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pytest  # noqa: E402

TEXT_A = ("Кошка сидит на ковре и смотрит в окно. За окном идёт дождь и дует ветер. "
          "Ветер качает деревья за окном, дождь стучит по крыше.")
TEXT_B = ("Кошка сидит на ковре и смотрит в окно. За окном светит солнце. "
          "Собака спит у двери и видит сны о костях.")
TEXT_C = ("Банан растёт на пальме в тропиках далеко от моря снега и льда горных "
          "вершин, где пингвины ловят рыбу в холодных водах океана.")
BORROWED = "Кошка сидит на ковре и смотрит в окно"


@pytest.fixture
def text_a() -> str:
    return TEXT_A


@pytest.fixture
def text_b() -> str:
    return TEXT_B


@pytest.fixture
def text_c() -> str:
    return TEXT_C


@pytest.fixture
def borrowed() -> str:
    return BORROWED
