#! /usr/bin/env python
# coding: latin-1
# e.g.
#  python run_manual.py -T 28 -g 4
import os, sys, time, datetime
import csv
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.gridspec as gridspec
import numpy as np
from utils import warning, checkGUIMode
from monitor import monitor
from chamber_commands import defaultip, connectClimateChamber, setSimServVerbosity
from argparse import ArgumentParser

description = """Stop running the climate chamber."""
parser = ArgumentParser(prog="stop", description=description, epilog="Good luck!")
parser.add_argument(
    "-W",
    "--warmup",
    dest="warmup",
    default=False,
    action="store_true",
    help="force warm-up",
)
parser.add_argument(
    "-T",
    "--target",
    dest="target",
    type=float,
    default=20.0,
    action="store",
    help="target temperature for warm-up in degrees Celsius",
)
parser.add_argument(
    "-g",
    "--gradient",
    dest="gradient",
    type=float,
    default=5.0,
    action="store",
    help="gradient in K/min.",
)
parser.add_argument(
    "-t",
    "--time",
    dest="dtime",
    type=int,
    default=-1,
    action="store",
    help="duration of data taking in seconds",
)
parser.add_argument(
    "-n",
    "--nsamples",
    dest="nsamples",
    type=int,
    default=-1,
    action="store",
    help="number of data readings; -1 for indefinite monitoring (until monitor window closes or monitoring is interrupted)",
)
parser.add_argument(
    "-s",
    "--stepsize",
    dest="stepsize",
    type=int,
    default=8,
    action="store",
    help="sampling frequency of data reading in seconds",
)
parser.add_argument(
    "-w",
    "--width",
    dest="twidth",
    type=float,
    default=1000,
    action="store",
    help="width of time axis in seconds",
)
parser.add_argument(
    "-o",
    "--output",
    dest="output",
    type=str,
    default="monitor.csv",
    action="store",
    help="output log file with monitoring data (csv format)",
)
parser.add_argument(
    "-i",
    "--ip",
    dest="ip",
    type=str,
    default=defaultip,
    action="store",
    help="IP address of climate chamber controller",
)
parser.add_argument(
    "-m",
    "--monitor",
    dest="monitor",
    default=False,
    action="store_true",
    help="monitor with GUI window",
)
parser.add_argument(
    "-v",
    "--verbose",
    dest="verbose",
    default=False,
    action="store_true",
    help="set verbose",
)
args = parser.parse_args()


def main(args):

    # CHECKS
    args.monitor = checkGUIMode(not args.monitor)
    setSimServVerbosity(args.verbose)

    # CONNECT
    print("Connecting to climate chamber...")
    chamber = connectClimateChamber(ip=args.ip)

    # STOP & MONITOR
    if args.warmup:
        chamber.forceWarmUp(args.target, args.gradient)
    else:
        chamber.stop()
    monitor(
        chamber,
        batch=args.monitor,
        out=args.output,
        nsamples=args.nsamples,
        tstep=args.stepsize,
        twidth=args.twidth,
    )

    # DISCONNECT
    print("Closing connection...")
    chamber.disconnect()


if __name__ == "__main__":
    main(args)
