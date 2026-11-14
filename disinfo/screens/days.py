'''Today's day: a French public holiday (the date gets a red line), a notable day, Diwali or Holi.
A small card while there's one today or tomorrow; flip_info's date gets the red line too.
'''
import datetime as dt
from functools import cache

from disinfo import fonts
from discore.elements import Frame
from discore.text import TextStyle, text
from discore.layouts import vstack, hstack
from discore.widget import Widget
from discore.data_structures import FrameState
from PIL import Image

RED = '#e0403a'
s_date = TextStyle(font=fonts.bitocra7, color='@fg2')
s_name = TextStyle(font=fonts.bitocra7, color='#e0e0e0')
s_soon = TextStyle(font=fonts.bitocra7, color='@fg3')
DAYS = ('LUN', 'MAR', 'MER', 'JEU', 'VEN', 'SAM', 'DIM')
MONTHS = ('JAN', 'FÉV', 'MAR', 'AVR', 'MAI', 'JUIN', 'JUIL', 'AOÛT', 'SEPT', 'OCT', 'NOV', 'DÉC')

# Lunar: from the Indian calendars (drikpanchang), Holi = the day of colours. Add years as they come.
INDIA = {
    dt.date(2026, 3, 4): 'Holi', dt.date(2026, 11, 8): 'Diwali',
    dt.date(2027, 3, 22): 'Holi', dt.date(2027, 10, 29): 'Diwali',
    dt.date(2028, 3, 11): 'Holi', dt.date(2028, 10, 17): 'Diwali',
}


def easter(y: int) -> dt.date:
    # Anonymous Gregorian computus
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * l) // 433
    month = (h + l - 7 * m + 90) // 25
    return dt.date(y, month, (h + l - 7 * m + 33 * month + 19) % 32)

def nth(y: int, month: int, weekday: int, n: int) -> dt.date:
    # The nth weekday of a month; n = -1: the last
    if n > 0:
        first = dt.date(y, month, 1)
        return first + dt.timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))
    last = dt.date(y + month // 12, month % 12 + 1, 1) - dt.timedelta(days=1)
    return last - dt.timedelta(days=(last.weekday() - weekday) % 7)

@cache
def year(y: int) -> dict[dt.date, tuple[str, bool]]:
    '''date -> (name, a public holiday)'''
    e = easter(y)
    off = lambda n: e + dt.timedelta(days=n)
    holidays = {
        dt.date(y, 1, 1): "Jour de l'an", off(1): 'Lundi de Pâques', dt.date(y, 5, 1): 'Fête du Travail',
        dt.date(y, 5, 8): 'Victoire 1945', off(39): 'Ascension', off(50): 'Lundi de Pentecôte',
        dt.date(y, 7, 14): 'Fête nationale', dt.date(y, 8, 15): 'Assomption', dt.date(y, 11, 1): 'Toussaint',
        dt.date(y, 11, 11): 'Armistice 1918', dt.date(y, 12, 25): 'Noël',
    }
    # Mothers' day: the last Sunday of May, a week later when that's Pentecost
    mothers = nth(y, 5, 6, -1)
    if mothers == off(49):
        mothers += dt.timedelta(days=7)
    notable = [
        (dt.date(y, 1, 6), 'Épiphanie'), (dt.date(y, 2, 2), 'Chandeleur'), (dt.date(y, 2, 14), 'Saint-Valentin'),
        (off(-47), 'Mardi gras'), (e, 'Pâques'), (off(49), 'Pentecôte'), (mothers, 'Fête des mères'),
        (nth(y, 6, 6, 3), 'Fête des pères'), (dt.date(y, 6, 21), 'Fête de la musique'),
        (nth(y, 3, 6, -1), "Heure d'été"), (nth(y, 10, 6, -1), "Heure d'hiver"),
        (nth(y, 9, 5, 3), 'Journées du patrimoine'), (dt.date(y, 10, 31), 'Halloween'),
        (nth(y, 11, 3, 3), 'Beaujolais nouveau'), (dt.date(y, 12, 24), 'Réveillon'), (dt.date(y, 12, 31), 'Saint-Sylvestre'),
        *(kv for kv in INDIA.items() if kv[0].year == y),
    ]
    out = {d: (n, True) for d, n in holidays.items()}
    for d, n in notable:            # two on one day: both (the fathers' day on the music's)
        out[d] = (f'{out[d][0]} · {n}', out[d][1]) if d in out else (n, False)
    return out

def day(d: dt.date) -> tuple[str, bool] | None:
    return year(d.year).get(d)

def holiday(d: dt.date) -> bool:
    return bool((x := day(d)) and x[1])


def underline(f: Frame, color: str = RED) -> Frame:
    img = Image.new('RGBA', (f.width, f.height + 2), (0, 0, 0, 0))
    img.alpha_composite(f.image, (0, 0))
    img.paste(color, (0, f.height + 1, f.width, f.height + 2))
    return Frame(img, hash=('underline', f.hash, color))

def composer(fs: FrameState) -> Frame | None:
    today = fs.now.date()
    if (x := day(today)):
        name, off = x
        date = text(f'{DAYS[today.weekday()]} {today.day} {MONTHS[today.month - 1]}', s_date)
        return vstack([underline(date) if off else date, text(name, s_name)], gap=2, align='left').tag('days')
    # Tomorrow's, from the evening before (a holiday from noon: the alarm, the shopping)
    tomorrow = today + dt.timedelta(days=1)
    if (x := day(tomorrow)) and fs.now.hour >= (12 if x[1] else 17):
        name, off = x
        return hstack([text('demain', s_soon), text(name, TextStyle(font=s_name.font, color=RED if off else s_name.color))],
                      gap=3, align='bottom').tag('days.tomorrow')
    return None

def widget(fs: FrameState) -> Widget:
    return Widget('days', composer(fs), priority=2 if holiday(fs.now.date()) else 1)
