"""374 hold test. GPIO framing, D4 = CP."""
import argparse
import csv
import time
from pathlib import Path

IDLE = 0xf0  # D7..D4 = CE#, OE#, WE#, 374 CP. Clock high between pulses.

def d(value):
    return bytes([0x80,value,0xf0])

INPUT = b'\x82\x00\x00'

def frame(code):
    # A0 is tied low. Keep CP high until RAM has driven a stable byte.
    select = d(0x70)
    write = (d(IDLE)*2 + bytes([0x82,code,0xff]) + select*3
             + d(0x50)*8 + select*3 + d(IDLE)*2 + INPUT)
    read = (d(IDLE)*2 + select*2 + d(0x30)*8 + b'\x83'
            + d(0x20)*4 + d(0x30)*4 + b'\x83' + select*2 + d(IDLE)*2)
    return write + read

def send(dev, packet, n):
    payload = packet + b'\x87'
    if dev.write(payload) != len(payload):
        raise IOError('Short MPSSE write')
    reply = dev.read(n)
    if len(reply) != n:
        raise IOError('Short MPSSE reply')
    return reply

