#! /usr/bin/env python
# coding: latin-1
# e.g.
#  python run_program.py -p 2 -r 1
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

description = """Run program in climate chamber."""
parser = ArgumentParser(
    prog="run_program", description=description, epilog="Good luck!"
)
parser.add_argument(
    "-p",
    "--program",
    dest="prgmid",
    type=int,
    default=2,
    action="store",
    help="program number",
)
parser.add_argument(
    "-r",
    "--nruns",
    dest="nruns",
    type=int,
    default=1,
    action="store",
    help="number of program runtroughs",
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
    default=10,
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
    "-b",
    "--batch",
    dest="batchmode",
    default=False,
    action="store_true",
    help="monitor in batch mode (no GUI window)",
)
parser.add_argument(
    "-U",
    "--no-ui",
    dest="noui",
    default=False,
    action="store_true",
    help="monitor without opening the GUI window",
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


def checkProgram(chamber, prgmid):
    """Check whether a program with given number exists,
    and return name if it does, otherwise None."""
    nprgm = chamber.sendSimServCmd("GET PRGM NUM")
    assert prgmid <= nprgm, "Did not find program %d out of %d available programs" % (
        prgmid,
        nprgm,
    )
    return True


def startProgram(chamber, prgmid, nruns=1):
    """Start manual run."""
    checkProgram(chamber, prgmid)
    print("Starting program %s..." % (prgmid))
    chamber.sendSimServCmd("START PRGM", [prgmid, nruns])
    time.sleep(2)
    prgmname = str(chamber.sendSimServCmd("GET PRGM NAME")[0])
    print("Started pogram '%s'" % (prgmname))


def stopProgram(chamber):
    """Stop manual run."""
    print("Stopping program...")
    chamber.sendSimServCmd("STOP PRGM")


def main(args):

    # CHECKS
    use_gui = checkGUIMode(args.batchmode or args.noui)
    args.batchmode = args.batchmode or (not args.noui and not use_gui)
    args.noui = args.noui or (not args.batchmode and not use_gui)
    setSimServVerbosity(args.verbose)

    # CONNECT
    print("Connecting to climate chamber...")
    chamber = connectClimateChamber(ip=args.ip)

    # RUN & MONITOR
    prgmid = args.prgmid
    nruns = args.nruns
    startProgram(chamber, prgmid, nruns)
    monitor(
        chamber,
        batch=args.batchmode,
        no_ui=args.noui,
        out=args.output,
        nsamples=args.nsamples,
        tstep=args.stepsize,
        twidth=args.twidth,
    )
    stopProgram(chamber)

    # DISCONNECT
    print("Closing connection...")
    chamber.disconnect()


if __name__ == "__main__":
    main(args)
