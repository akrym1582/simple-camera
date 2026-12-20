#!/bin/sh
set -eu
avr-gcc -mmcu=attiny402 -Os -Wall -Wextra -Werror -o power.elf power.c
avr-size power.elf
avr-objcopy -O ihex -R .eeprom power.elf power.hex
