#! /usr/bin/env python
# coding: latin-1
import os, sys, time, datetime
import socket

sys.path.append(os.path.dirname(__file__))
from chamber_commands import (
    connectClimateChamber,
    defaultip,
    setSimServVerbosity,
    getRunStatusSafe,
    checkActiveWarnings,
    getActiveWarnings,
    SimServCommandError,
)


def addRow(col1, col2="", just=38):
    return "\n    " + col1.ljust(just) + "  " + col2.ljust(just)


def addTag(logname, tag):
    """Add tag before file extension."""
    if "_" != tag[0]:
        tag = "_" + tag
    if "." in logname:
        parts = logname.split(".")
        parts[-2] += tag
        logname = ".".join(parts)
    else:
        logname = logname + tag
    return logname


def writeMessages(logname, messages, tag=""):
    """Write messages to file."""
    if tag:
        logname = addTag(logname, tag)
    with open(logname, "w+") as logfile:
        tnow = datetime.datetime.now()
        logfile.write(tnow.strftime("%d-%m-%Y %H:%M:%S"))
        for message in messages:
            logfile.write("\n" + message)


def getCurrentStatus(**kwargs):
    """Get current status."""

    # SETTINGS
    ip = kwargs.get("ip", defaultip)
    logname = kwargs.get("out", "status.txt")
    tformat = "%d-%m-%Y %H:%M:%S"

    # CONNECT
    print("Connecting to climate chamber...")
    chamber = connectClimateChamber(ip=ip)

    # GET STATUS
    print("Checking status...")

    def safeRead(readfunc, formatter, default="N/A"):
        try:
            return formatter(readfunc())
        except Exception:
            return default

    tnow = datetime.datetime.now()
    nalarms, nwarns, nmsgs = 0, 0, 0
    if chamber == None:
        string = "  Climate chamber not found in network."
        string += addRow("IP address:  %s" % (ip))
        string += addRow("Time stamp:  %s" % (tnow.strftime(tformat)))
        string += addRow("Setpoint:    ", "Compr. air:  ")
        string += addRow("Temperature: ", "Dryer:       ")
        string += addRow("", "Messages:    ")
        string += addRow("", "Warnings:    ")
        string += addRow("", "Alarms:      ")
    else:
        nalarms = checkActiveWarnings(chamber, type=1)
        nwarns = checkActiveWarnings(chamber, type=2)
        nmsgs = checkActiveWarnings(chamber, type=4)
        setpstr = safeRead(chamber.getSetp, lambda x: "%8.3f" % x)
        tempstr = safeRead(chamber.getTemp, lambda x: "%8.3f" % x)
        airstr = safeRead(chamber.getAir, lambda x: ("ON" if x == 1 else "OFF"))
        drystr = safeRead(chamber.getDryer, lambda x: ("ON" if x == 1 else "OFF"))
        string = "  Climate chamber current status: %s" % (getRunStatusSafe(chamber))
        string += addRow("IP address:  %s" % (ip))
        string += addRow("Time stamp:  %s" % (tnow.strftime(tformat)))
        string += addRow("Setpoint:    %8s" % (setpstr), "Compr. air:  %4s" % (airstr))
        string += addRow("Temperature: %8s" % (tempstr), "Dryer:       %4s" % (drystr))
        string += addRow("", "Messages:    %4d" % (nmsgs))
        string += addRow("", "Warnings:    %4d" % (nwarns))
        string += addRow("", "Alarms:      %4d" % (nalarms))
    print("Status check finished!")

    # WRITE STATUS
    if logname:
        with open(logname, "w+") as logfile:
            print("Writing to '%s'" % logname)
            print(string)
            print("Writing status to '%s'..." % logname)
            logfile.write(string)
        if nalarms > 0:
            messages = getActiveWarnings(chamber, type=1)
            writeMessages(logname, messages, tag="alarms")
        if nwarns > 0:
            messages = getActiveWarnings(chamber, type=2)
            writeMessages(logname, messages, tag="warnings")
        if nmsgs > 0:
            messages = getActiveWarnings(chamber, type=4)
            writeMessages(logname, messages, tag="messages")

    # DISCONNECT
    print("Closing connection...")
    chamber.disconnect()


def main(args):
    setSimServVerbosity(args.verbose)

    # CHECK STATUS
    getCurrentStatus(ip=args.ip, out=args.output)


if __name__ == "__main__":
    from argparse import ArgumentParser

    description = """Monitor climate chamber."""
    parser = ArgumentParser(
        prog="monitor", description=description, epilog="Good luck!"
    )
    parser.add_argument(
        "-o",
        "--output",
        dest="output",
        type=str,
        default="status.txt",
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
        "-v",
        "--verbose",
        dest="verbose",
        default=False,
        action="store_true",
        help="set verbose",
    )
    args = parser.parse_args()
    main(args)
