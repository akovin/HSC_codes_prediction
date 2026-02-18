#!/bin/bash
python3.11 -m venv .myenv
source .myenv/bin/activate
pip install -r requirements.txt
python ./API/main.py && python ./Tg_Bot/bot.py