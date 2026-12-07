#!/bin/bash


export FLAG=${GZCTF_FLAG:-${FLAG:-"flag{test_flag_here}"}}


echo $FLAG > /flag
chmod 444 /flag


export FLAG=not_flag
export GZCTF_FLAG=not_flag


exec apache2-foreground