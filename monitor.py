#! /usr/bin/env python
# coding: latin-1
import csv
import datetime
import time

from utils import checkGUIMode, warning
from chamber_commands import (
    defaultip,
    connectClimateChamber,
    setSimServVerbosity,
    SimServCommandError,
)


def _read_chamber_values(chamber):
    temp = chamber.getTemp()
    setp = chamber.getSetp()
    air = chamber.getAir()
    dry = chamber.getDryer()
    return temp, setp, air, dry


def monitor(chamber, **kwargs):
    """Monitor chamber data in batch mode or Qt dashboard mode."""
    batchmode = kwargs.get("batch", False)
    noui = kwargs.get("no_ui", False)
    logname = kwargs.get("out", "monitor.csv")
    dtime = kwargs.get("dtime", -1)
    nsamples = kwargs.get("nsamples", -1)
    tstep = kwargs.get("tstep", 1)
    if nsamples > 0 and dtime < 0:
        dtime = tstep * nsamples

    if not batchmode and not noui:
        try:
            from qt_dashboard import run_monitor_dashboard
        except ModuleNotFoundError:
            warning(
                "PyQt5 is not installed. Falling back to batch mode. Install dependencies from pyproject.toml or environment.yaml."
            )
            batchmode = True
        else:
            run_monitor_dashboard(chamber, **kwargs)
            return

    tformat = "%d-%m-%Y %H:%M:%S"
    header = ["timestamp", "temp", "setp", "air", "dryer", "run"]
    with open(logname, "a+") as logfile:
        logger = csv.writer(logfile)
        if logfile.tell() == 0:
            logger.writerow(header)
            logfile.flush()
        print("Monitoring climate chamber...")
        print(
            "  %20s: %10s %10s %10s %10s"
            % ("timestamp", "temp", "setp", "air", "dryer")
        )
        tnow = datetime.datetime.now()
        tstop = tnow + datetime.timedelta(seconds=dtime) if dtime > 0 else None
        try:
            while not tstop or datetime.datetime.now() < tstop:
                tval = datetime.datetime.now()
                temp, setp, air, dry = _read_chamber_values(chamber)
                logger.writerow([tval.strftime(tformat), temp, setp, air, dry, 0])
                logfile.flush()
                print(
                    "  %20s: %10.3f %10.3f %10d %10d"
                    % (tval.strftime(tformat), temp, setp, air, dry)
                )
                time.sleep(tstep)
        except KeyboardInterrupt:
            print("Monitoring interrupted by user.")
        except SimServCommandError as err:
            warning(str(err))

    print("Monitoring finished!")


def main(args):
    use_gui = checkGUIMode(args.batchmode or args.noui)
    args.batchmode = args.batchmode or (not args.noui and not use_gui)
    args.noui = args.noui or (not args.batchmode and not use_gui)
    setSimServVerbosity(args.verbose)

    kwargs = {
        "batch": args.batchmode,
        "no_ui": args.noui,
        "out": args.output,
        "dtime": args.dtime,
        "nsamples": args.nsamples,
        "tstep": args.stepsize,
        "twidth": args.twidth,
    }

    print("Connecting to climate chamber...")
    chamber = connectClimateChamber(ip=args.ip)
    try:
        monitor(chamber, **kwargs)
    finally:
        print("Closing connection...")
        chamber.disconnect()


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser(
        prog="monitor", description="Monitor climate chamber.", epilog="Good luck!"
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
        help="number of data readings; -1 for indefinite monitoring",
    )
    parser.add_argument(
        "-s",
        "--stepsize",
        dest="stepsize",
        type=int,
        default=5,
        action="store",
        help="sampling interval in seconds",
    )
    parser.add_argument(
        "-w",
        "--width",
        dest="twidth",
        type=float,
        default=1200,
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
        help="output CSV log file",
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
        help="run in batch mode (no Qt dashboard)",
    )
    parser.add_argument(
        "-U",
        "--no-ui",
        dest="noui",
        default=False,
        action="store_true",
        help="disable the Qt dashboard without selecting batch mode",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        dest="verbose",
        default=False,
        action="store_true",
        help="enable verbose SIMSERV logs",
    )
    args = parser.parse_args()
    main(args)
