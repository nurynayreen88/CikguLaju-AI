"""Resolve one 30-minute lesson or two consecutive lessons from the same week."""
from dataclasses import dataclass
import re

@dataclass(frozen=True)
class Lesson:
    week:int
    slot:int
    title:str
    standards:tuple[str,...]

class InvalidSelection(ValueError): pass

def resolve(catalog, week, start, minutes, school):
    if (any(type(x) is not int for x in (week,start,minutes))
        or minutes not in (30,60) or school not in ('SK','SJK')):
        raise InvalidSelection('Pilihan tempoh atau sekolah tidak sah.')
    n=minutes//30
    if not 1<=start<=({'SK':6,'SJK':4}[school])-n+1:
        raise InvalidSelection('Tiada dua waktu berturutan dalam minggu pilihannya.')
    rows=tuple(catalog.get((week,i)) for i in range(start,start+n))
    if any(r is None or r.week!=week or r.slot!=start+i for i,r in enumerate(rows)):
        raise InvalidSelection('Bahan waktu ini belum tersedia.')
    return rows

def options(catalog,week,minutes,school):
    valid=[]
    for start in range(1,7):
        try: valid.append(resolve(catalog,week,start,minutes,school))
        except InvalidSelection: pass
    return valid

def duration_from_schedule(start,end):
    def minute(s):
        if not isinstance(s,str) or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',s):
            raise InvalidSelection('Masa jadual tidak sah.')
        h,m=map(int,s.split(':'))
        return h*60+m
    elapsed=minute(end)-minute(start)
    if elapsed not in (30,60):
        raise InvalidSelection('Pilih slot jadual 30 atau 60 minit.')
    return elapsed
