#!/bin/bash


RAW_FLAG=${FLAG:-"test_flag_here"}


if [[ $RAW_FLAG != *"{"* ]]; then
    FINAL_FLAG="SYC{${RAW_FLAG}}"
else
    FINAL_FLAG="$RAW_FLAG"
fi


echo "$FINAL_FLAG" > /flag
chmod 444 /flag


export FLAG=not_flag
export RAW_FLAG=not_flag
export FINAL_FLAG=not_flag


exec su - ctf -s /bin/bash -c "cd /app && python app.py"