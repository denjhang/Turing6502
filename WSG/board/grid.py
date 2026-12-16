"""Generate the 830 MB-102 hole centres and five-hole contact groups in pitch units."""
import json
from pathlib import Path

grid = {}
def rails(side, first):
    for sign, y in [('+', first), ('-', first + 1)]:
        for i in range(50):
            grid[f'{side}{sign}{i+1}'] = [3+i+i//5, y, side+sign]

rails("T", 1.25)
for row, letter in enumerate('abcdefghij'):
    y = round(16.01-row-(2 if row>=5 else 0), 2)
    for col in range(1, 64):
        grid[f'{letter}{col}'] = [col, y, f'c{col}'+('L' if row<5 else 'U')]
rails("B", 18.77)
assert len(grid) == 830
if __name__ == '__main__':
    Path(__file__).with_name("mb102.json").write_text(json.dumps(grid,separators=(',',':')),encoding="utf8")
