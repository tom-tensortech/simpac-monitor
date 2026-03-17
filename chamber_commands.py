#! /usr/bin/env python
# coding: latin-1
import os, sys
import socket

sys.path.append(os.path.dirname(__file__))
from utils import warning

_SIMSERV_VERBOSE = False
_UNSUPPORTED_COMMANDS_BY_CLIENT = {}


class SimServCommandError(RuntimeError):
    """Raised when the chamber controller returns a non-success response code."""

    def __init__(self, code, message, cmdstr=None, cmdid=None, args=None):
        details = "SIMSERV error %s: %s" % (code, message)
        if cmdstr is not None:
            details += " | cmd='%s'" % cmdstr
        if cmdid is not None:
            details += " | id=%s" % cmdid
        if args:
            details += " | args=%s" % list(args)
        super(SimServCommandError, self).__init__(details)
        self.code = code
        self.message = message
        self.cmdstr = cmdstr
        self.cmdid = cmdid
        self.args = list(args or [])


def setSimServVerbosity(enabled):
    """Enable or disable command-level SIMSERV logging globally."""
    global _SIMSERV_VERBOSE
    _SIMSERV_VERBOSE = bool(enabled)


def _safeSetAttr(obj, key, value):
    try:
        setattr(obj, key, value)
    except Exception:
        return False
    return True


_DIALOG_BACKEND = "none"


def _qmessage(kind, title, text):
    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    if kind == "ask":
        answer = QMessageBox.question(
            None, title, text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        return answer == QMessageBox.Yes
    QMessageBox.information(None, title, text)
    return None


def askyesno(*args, **kwargs):
    return False


def showinfo(*args, **kwargs):
    return None


if "DISPLAY" in os.environ:
    try:
        from PyQt5.QtWidgets import QApplication, QMessageBox

        def askyesno(title, message):
            return _qmessage("ask", title, message)

        def showinfo(title, message):
            return _qmessage("info", title, message)

        _DIALOG_BACKEND = "qt"
    except Exception:
        warning("No Qt dialog backend available; GUI confirmations are disabled.")

# CLIMATE CHAMBER IP
defaultip = "130.60.164.198"  #'169.254.219.152'

# SIMSERV COMMAND
# CMD + SR + CBR + CR
# CMD + SR + CBR + SR + ARG + CR
# CMD = Command No. (5-digit)
# CBR = Chamber index
# ARG = Argument 1-4

# SEPARATORS
SR = b"\xb6"  # separator character (ASCII code 182)
CR = b"\r"  # carriage return terminator (ASCII code 13)
LF = b"\n"  # line feed newline (ASCII code 10)

# RESPONSE CODES
err_dict = {
    1: "Command is accepted and executed.",
    -5: "Command number transmitted is unidentified!",
    -6: "Too few or incorrect parameters entered!",
    -8: "Data could not be read!",
}

# COMMAND DICT
cmd_dict = {}
cmd_dict["GET"] = {
    "CHAMBER": {
        "INFO": 99997,
        "STATUS": 10012,  # 1: test not running, 3: test running,
        # +4: warnings present, +8: alarms present
    },
    "CTRL_VAR": {
        "NUM": 11018,
        "NAME": 11026,
        "UNIT": 11023,
        "SETPOINT": 11002,
        "VAL": 11004,  # read actual value (e.g. temperature)
        "INPUT_LIM_MIN": 11007,
        "INPUT_LIM_MAX": 11009,
        "WARN_LIM_MIN": 11016,
        "WARN_LIM_MAX": 11017,
        "ALARM_LIM_MIN": 11014,
        "ALARM_LIM_MAX": 11015,
    },
    "CTRL_VAL": {
        "NUM": 13007,
        "NAME": 13011,
        "UNIT": 13010,
        "SETPOINT": 13005,
        "INPUT_LIM_MIN": 13002,
        "INPUT_LIM_MAX": 13004,
    },
    "MEAS_VAL": {
        "NUM": 12012,
        "NAME": 12019,
        "UNIT": 12016,
        "VAL": 12002,
        "WARN_LIM_MIN": 12010,
        "WARN_LIM_MAX": 12011,
        "ALARM_LIM_MIN": 12008,
        "ALARM_LIM_MAX": 12009,
    },
    "DIGI_IN": {
        "NUM": 15004,
        "NAME": 15005,
        "VAL": 15002,
    },
    "DIGI_OUT": {
        "NUM": 14007,
        "NAME": 14010,  # No.
        "VAL": 14003,  # No.+1
    },
    "MSG": {  # MESSAGES
        "NUM": 17002,
        "NAME": 17007,
        "TYPE": 17005,  # 1: alarm, 2: warning, 4: info
        "CATEGORY": 17111,  # 1: AlarmStop
        "TEXT": 17007,
        "STATUS": 17009,  # 0: not active, 1: active
    },
    "ERROR": {
        "PLC_LIST": 17012,  # No. active PLC errors, separated by <SR>
        "ID_LIST": 17012,  # No. active ID errors, separated by <SR>
    },
    "GRAD_UP": {
        "VAL": 11066,
    },
    "GRAD_DWN": {
        "VAL": 11070,
    },
    "PRGM": {  # PROGRAM
        "NUM": 19204,  # number of the program running
        "NAME": 19031,
        "LOOPS": 19004,  # 1: number of runthroughs, 2: number of loops
        "LOOPS_DONE": 19006,  # 1: number of runthroughs, 2: number of loops
        "START_DATE": 19207,  # YYYY-MM-DD-hh-mm-ss
        "LEAD_TIME": 19009,  # pre-run time in seconds
        "ACTIVE_TIME": 19021,  # program runtime in seconds
        "STATUS": 19210,  # 0: not running, 1: running, +2: pauses, +4: waiting for actual value
        # 8: stops, 16: waiting for start time, +32 pause via PLC
    },
}
cmd_dict["SET"] = {
    "CTRL_VAR": {
        "SETPOINT": 11001,
    },
    "CTRL_VAL": {
        "SETPOINT": 13006,
    },
    "DIGI_OUT": {
        "VAL": 14001,  # No.+1
    },
    "GRAD_UP": {
        "VAL": 11068,
    },
    "GRAD_DWN": {
        "VAL": 11072,
    },
    "PRGM": {
        "NUM": 19204,  # number of the program running
        "CTRL": 19209,  # 1 + <2: Pause, 4: Resume>
        "LOOPS": 19003,  # <No.> + 0
        "START_DATE": 19208,  # 1 + <YYYY-MM-DD-hh-mm-ss>
        "LEAD_TIME": 19010,  # 1 + <pre-run time in seconds>
        "NAME": 19031,
        "NAME": 19031,
    },
}
cmd_dict["START"] = {
    "MANUAL": 14001,  # start manual mode: 1 + <0: off, 1: on>
    "PRGM": 19014,  # <No.> + <number of runthroughs>
}
cmd_dict["STOP"] = {
    "PRGM": 19015,  # stop currently running program
}
cmd_dict["RESET"] = {
    "ERROR": 17012,  # reset all errors
}

# SHORT HAND COMMANDS
getDewp = lambda c: 18.0
getTemp = lambda c: float(sendSimServCmd(c, "GET CTRL_VAR VAL", [1])[0])
getSetp = lambda c: float(sendSimServCmd(c, "GET CTRL_VAR SETPOINT", [1])[0])
getAir = lambda c: int(sendSimServCmd(c, "GET DIGI_OUT VAL", [7])[0])
getDryer = lambda c: int(sendSimServCmd(c, "GET DIGI_OUT VAL", [8])[0])
startRun = lambda c: sendSimServCmd(c, "START MANUAL", [1, 1])
stopRun = lambda c: sendSimServCmd(c, "START MANUAL", [1, 0])


# CLIMATE CHAMBER CLASS
class ClimateChamber(object):
    """Thin wrapper around a TCP socket with SIMSERV helper methods."""

    def __init__(self, sock, ip=None, port=None):
        self._sock = sock
        self.ip = ip
        self.port = port
        self._unsupported_commands = set()
        self._capabilities = {}

    def send(self, *args, **kwargs):
        return self._sock.send(*args, **kwargs)

    def recv(self, *args, **kwargs):
        return self._sock.recv(*args, **kwargs)

    def close(self):
        return self._sock.close()

    def disconnect(self):
        return self.close()

    def fileno(self):
        return self._sock.fileno()

    def getTemp(self):
        return getTemp(self)

    def getSetp(self):
        return getSetp(self)

    def getAir(self):
        return getAir(self)

    def getDryer(self):
        return getDryer(self)

    def startRun(self):
        return startRun(self)

    def stopRun(self):
        return stopRun(self)

    def sendSimServCmd(self, *args, **kwargs):
        return sendSimServCmd(self, *args, **kwargs)

    def forceWarmUp(self, *args, **kwargs):
        return forceWarmUp(self, *args, **kwargs)

    def stop(self, *args, **kwargs):
        return stopClimateChamber(self, *args, **kwargs)

    def __getattr__(self, name):
        return getattr(self._sock, name)


def _getUnsupportedCommandsCache(client):
    cache = getattr(client, "_unsupported_commands", None)
    if isinstance(cache, set):
        return cache
    if _safeSetAttr(client, "_unsupported_commands", set()):
        return getattr(client, "_unsupported_commands")
    key = id(client)
    if key not in _UNSUPPORTED_COMMANDS_BY_CLIENT:
        _UNSUPPORTED_COMMANDS_BY_CLIENT[key] = set()
    return _UNSUPPORTED_COMMANDS_BY_CLIENT[key]


def _resolveCommandId(cmdstr):
    cmdid = cmd_dict
    commands = cmdstr.split()
    for command in commands:
        assert isinstance(cmdid, dict), "Command '%s' not in dictionary: %s" % (
            command,
            cmdid,
        )
        assert command in cmdid, "cmdid is not a dictionary: %s" % (cmdid)
        cmdid = cmdid[command]
    assert isinstance(cmdid, int), "Command ID '%s' is not an integer!" % (cmdid)
    return cmdid


def sendSimServCmd(
    client, cmdstr, args=None, chamber=1, verbose=False, strict=True, optional=False
):
    """Execute command from given string."""
    if args is None:
        args = []
    unsupported = _getUnsupportedCommandsCache(client)
    if optional and cmdstr in unsupported:
        return []
    cmdid = _resolveCommandId(cmdstr)
    verbose = bool(verbose or _SIMSERV_VERBOSE)
    command = ceateSimServCmd(cmdid, args, chamber=chamber, verbose=verbose)
    if verbose:
        print("SIMSERV >> cmd='%s' id=%d args=%s" % (cmdstr, cmdid, list(args)))
    client.send(command)
    data = client.recv(512)
    try:
        return unpackSimServData(
            data, cmdstr=cmdstr, cmdid=cmdid, args=args, strict=strict, verbose=verbose
        )
    except SimServCommandError as err:
        if optional and err.code == -5:
            unsupported.add(cmdstr)
            warning("Disabling unsupported command: %s (id=%d)" % (cmdstr, cmdid))
            return []
        raise


def createSimServCmdFromString(cmdstr, args=None, chamber=1, verbose=False):
    """Execute command from given string."""
    if args is None:
        args = []
    cmdid = _resolveCommandId(cmdstr)
    if verbose:
        print("Command ID = %s ('%s')" % (cmdid, cmdstr))
    command = ceateSimServCmd(cmdid, args, chamber=chamber, verbose=verbose)
    return command


def ceateSimServCmd(cmdID, arglist=None, chamber=1, verbose=False):
    """Create valid simserv command with separators."""
    if arglist is None:
        arglist = []
    cmd = str(cmdID).encode("ascii")  # command ID
    cmd = cmd + SR + str(chamber).encode("ascii")  # chamber index, b'1'
    for arg in arglist:
        cmd = cmd + SR
        cmd = cmd + str(arg).encode("ascii")
    cmd = cmd + CR
    if verbose:
        print("SIMSERV payload = %r" % cmd)
    return cmd


def unpackSimServData(
    data, cmdstr=None, cmdid=None, args=None, strict=True, verbose=False
):
    """Format for output."""
    fields = data.rstrip(CR + LF).split(SR)
    assert len(fields) > 0, "Unknown data output: '%s'" % fields
    code = int(fields[0])
    if code != 1:
        message = err_dict.get(code, "UNKNOWN ERROR (%s)!" % code)
        if strict:
            raise SimServCommandError(
                code, message, cmdstr=cmdstr, cmdid=cmdid, args=args
            )
        detail = "SIMSERV error %s: %s" % (code, message)
        if cmdstr is not None:
            detail += " | cmd='%s'" % cmdstr
        if cmdid is not None:
            detail += " | id=%s" % cmdid
        if args:
            detail += " | args=%s" % list(args)
        warning(detail)
        return []
    output = [o.decode() for o in fields[1:]]
    if verbose:
        print("SIMSERV << %s" % output)
    return output


def connectClimateChamber(ip=defaultip, port=2049, timeout=5.0):
    """Connect to climate chamber via give IP address."""
    try:
        socket.inet_aton(ip)
    except socket.error:
        raise IOError("Socket error! Could not find IP %s!" % ip)
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)  # create stream socket
    if timeout is not None:
        client.settimeout(timeout)
    client.connect((ip, port))  # connect to protocol server
    if timeout is not None:
        client.settimeout(None)
    chamber = ClimateChamber(client, ip=ip, port=port)
    probeSimServCapabilities(chamber)
    return chamber


def probeSimServCapabilities(client):
    """Probe optional commands once to avoid repetitive warning spam."""
    capabilities = {}
    checks = [
        ("messages", "GET MSG NUM"),
        ("chamber_status", "GET CHAMBER STATUS"),
    ]
    for name, cmd in checks:
        out = sendSimServCmd(client, cmd, optional=True, strict=False)
        capabilities[name] = bool(out)
    _safeSetAttr(client, "_capabilities", capabilities)
    return capabilities


def forceWarmUp(client, target=24, gradient=3):
    """Force warm up."""
    if int(sendSimServCmd(client, "GET PRGM STATUS")[0]) != 0:
        sendSimServCmd(client, "STOP PRGM")
    assert isinstance(target, float) or isinstance(
        target, int
    ), "Target temperature (%s\u00b0C) is not a number!" % (target)
    warning(
        "Force warm up to target temperature %.1f\u00b0C with a gradient of %.1f K/min..."
        % (target, gradient)
    )
    sendSimServCmd(client, "SET CTRL_VAR SETPOINT", [1, target])
    sendSimServCmd(client, "SET GRAD_UP VAL", [1, gradient])
    sendSimServCmd(client, "SET GRAD_DWN VAL", [1, gradient])
    print("Turning on compressed air and dryer...")
    sendSimServCmd(client, "SET DIGI_OUT VAL", [7, 1])  # AIR1  ON
    sendSimServCmd(client, "SET DIGI_OUT VAL", [8, 1])  # DRYER ON
    print("Starting forced warm-up to %.3f\u00b0C..." % target)
    sendSimServCmd(client, "START MANUAL", [1, 1])
    warning("Please turn the climate box off yourself!")


def forceWarmUpEvent(client, **kwargs):
    """Force warm up."""
    if askyesno("Verify", "Really force warm-up?"):
        forceWarmUp(client, **kwargs)
    else:
        print("Abort force warm-up!")


def stopClimateChamber(client):
    """Stop climate box."""
    pgmstatus = int(sendSimServCmd(client, "GET PRGM STATUS")[0])
    temp = getTemp(client)
    if pgmstatus != 0:
        prgmid = int(sendSimServCmd(client, "GET PRGM NUM")[0])
        out = sendSimServCmd(client, "GET PRGM NAME", optional=True, strict=False)
        if not out and prgmid > 0:
            out = sendSimServCmd(
                client, "GET PRGM NAME", [prgmid], optional=True, strict=False
            )
        prgmname = str(out[0]) if out else "#%d" % prgmid
        warning(
            "Stop program '%s' (%d) at temperature %.1f\u00b0C without warm-up..."
            % (prgmname, prgmid, temp)
        )
        sendSimServCmd(client, "STOP PRGM")
    else:
        warning(
            "Stop manual run at temperature %.1f\u00b0C without warm-up..." % (temp)
        )
        sendSimServCmd(client, "START MANUAL", [1, 0])


def stopClimateChamberEvent(client):
    """Stop climate box."""
    pgmstatus = int(sendSimServCmd(client, "GET PRGM STATUS")[0])
    if askyesno(
        "Verify", "Really stop %s?" % ("manual run" if pgmstatus == 0 else "program")
    ):
        stopClimateChamber(client)
    else:
        print("Abort interuption!")


def checkActiveWarnings(client, **kwargs):
    out = sendSimServCmd(client, "GET MSG NUM", optional=True, strict=False)
    if not out:
        return 0
    nmsg = int(out[0])
    nactive = 0
    if nmsg > 0:
        for i in range(1, nmsg + 1):
            status_out = sendSimServCmd(
                client, "GET MSG STATUS", [i], optional=True, strict=False
            )
            type_out = sendSimServCmd(
                client, "GET MSG TYPE", [i], optional=True, strict=False
            )
            if not status_out or not type_out:
                continue
            status = int(status_out[0])
            mtype = int(type_out[0])
            if status == 1 and mtype & kwargs.get("type", 3):  # alarm or warning
                nactive += 1
    return nactive


def checkInterlock(client, temp, dewp, warmup=False):
    """Check if the dewpoint has reach the temperature."""
    if temp < dewp + 5:
        warning(
            "INTERLOCK! Temperature (%.2f\u00b0C) %s dewpoint (%.2f\u00b0C)!"
            % (temp, "lower than" if dewp > temp else "within 5\u00b0C of", dewp)
        )
        if warmup:
            forceWarmUp(client)


def getActiveWarnings(client, **kwargs):
    """Get active messages; by default alarms and warnings only."""
    out = sendSimServCmd(client, "GET MSG NUM", optional=True, strict=False)
    if not out:
        return []
    nmsg = int(out[0])
    messages = []
    for i in range(1, nmsg + 1):
        status_out = sendSimServCmd(
            client, "GET MSG STATUS", [i], optional=True, strict=False
        )
        type_out = sendSimServCmd(
            client, "GET MSG TYPE", [i], optional=True, strict=False
        )
        if not status_out or not type_out:
            continue
        status = int(status_out[0])
        mtype = int(type_out[0])
        if status == 1 and mtype & kwargs.get("type", 3):  # alarm or warning
            msg_out = sendSimServCmd(
                client, "GET MSG TEXT", [i], optional=True, strict=False
            )
            if not msg_out:
                continue
            message = str(msg_out[0])
            mtext = "ALARM!" if mtype & 1 else "Warning!" if mtype & 2 else "Info:"
            messages.append("%s %s" % (mtext, message))
    return messages


def openActiveWarnings(client, **kwargs):
    """Open active messages; by default alarms and warnings only."""
    print("MESSAGES NOT TESTED!")
    out = sendSimServCmd(client, "GET MSG NUM", optional=True, strict=False)
    if not out:
        return
    nmsg = int(out[0])
    messages = getActiveWarnings(client, **kwargs)
    if messages:
        allmessages = "Found the following active alarms/warnings:" + "\n  ".join(
            messages
        )
        print(allmessages)
        showinfo("Found active warnings", allmessages)


def getRunStatus(client):
    """Get the name of the running program."""
    prgmid = int(sendSimServCmd(client, "GET PRGM NUM")[0])
    prgmname = "Not running"
    if prgmid > 0:
        # Chamber firmwares differ: some return current program name without args,
        # others accept an explicit program index.
        out = sendSimServCmd(client, "GET PRGM NAME")
        if not out:
            out = sendSimServCmd(client, "GET PRGM NAME", [prgmid])
        prgmname = "Program '%s'" % (str(out[0])) if out else "Program #%d" % prgmid
    else:
        out = sendSimServCmd(client, "GET CHAMBER STATUS", optional=True, strict=False)
        if out and int(out[0]) > 1:
            prgmname = "Manual run"
    return prgmname


def getRunStatusSafe(client):
    """Best-effort status helper for UIs; returns a stable fallback on protocol errors."""
    try:
        return getRunStatus(client)
    except Exception as err:
        detail = str(err).strip()
        if not detail:
            detail = err.__class__.__name__
        return "Status unavailable (%s)" % detail
