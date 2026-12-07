#!/bin/sh


export FLAG=${GZCTF_FLAG:-${FLAG:-"flag{test_flag_here}"}}


echo $FLAG > /flag
chmod 444 /flag


unset FLAG
unset GZCTF_FLAG


exec apache2-foreground