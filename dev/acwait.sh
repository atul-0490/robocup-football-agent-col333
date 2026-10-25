#!/bin/bash
# Block until the laptop is on mains power and the CPU clock is back up (dev only).
until [ "$(cat /sys/class/power_supply/ADP1/online 2>/dev/null)" = "1" ]; do sleep 15; done
sleep 30
