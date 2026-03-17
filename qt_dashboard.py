#! /usr/bin/env python
# coding: latin-1
import csv
import datetime

from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import (
	QApplication,
	QFrame,
	QGridLayout,
	QHBoxLayout,
	QLabel,
	QMainWindow,
	QPushButton,
	QVBoxLayout,
	QWidget,
)

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import matplotlib.dates as mdates

from chamber_commands import (
	SimServCommandError,
	checkActiveWarnings,
	getRunStatusSafe,
)
from plotter import setTimeAxisMinorLocators
from utils import warning


def _parse_log_row(row):
	if not row:
		return None
	if row[0].strip().lower() == 'timestamp':
		return None
	if len(row)==10:
		stamp, temp, setp, _temp_YM1, _temp_YM2, _dewp_YM1, _dewp_YM2, air, dry, run = row
	elif len(row)==6:
		stamp, temp, setp, air, dry, run = row
	else:
		raise ValueError("Invalid monitor row length (%d)" % len(row))
	return stamp, float(temp), float(setp), int(air), int(dry), int(run)


class MonitorDashboard(QMainWindow):
	def __init__(self, chamber, **kwargs):
		super(MonitorDashboard, self).__init__()
		self.chamber = chamber
		self.logname = kwargs.get('out', 'monitor.csv')
		self.dtime = kwargs.get('dtime', -1)
		self.tstep = kwargs.get('tstep', 10)
		self.twidth = kwargs.get('twidth', 1200)
		self.ymin = kwargs.get('ymin', 8.0)
		self.ymax = kwargs.get('ymax', 40.0)
		self.tformat = '%d-%m-%Y %H:%M:%S'
		self.stop_at = None
		if self.dtime and self.dtime > 0:
			self.stop_at = datetime.datetime.now() + datetime.timedelta(seconds=self.dtime)

		self.tvals = []
		self.tempvals = []
		self.setpvals = []
		self.airvals = []
		self.dryvals = []
		self.runvals = []

		self.logfile = open(self.logname, 'a+')
		self.logger = csv.writer(self.logfile)
		if self.logfile.tell() == 0:
			self.logger.writerow(['timestamp', 'temp', 'setp', 'air', 'dryer', 'run'])
			self.logfile.flush()

		self._load_backlog()
		self._build_ui()
		self._refresh_status_only()

		self.timer = QTimer(self)
		self.timer.setInterval(int(self.tstep * 1000))
		self.timer.timeout.connect(self._poll_once)
		self.timer.start()

	def _load_backlog(self):
		try:
			with open(self.logname, 'r') as logfile:
				tback = datetime.datetime.now() - datetime.timedelta(days=2)
				for row in csv.reader(logfile):
					parsed = _parse_log_row(row)
					if parsed is None:
						continue
					stamp, temp, setp, air, dry, run = parsed
					tval = datetime.datetime.strptime(stamp, self.tformat)
					if tval < tback:
						continue
					self.tvals.append(tval)
					self.tempvals.append(temp)
					self.setpvals.append(setp)
					self.airvals.append(air)
					self.dryvals.append(dry)
					self.runvals.append(run)
					self.ymin = min(self.ymin, temp, setp)
					self.ymax = max(self.ymax, temp, setp)
		except Exception:
			pass

	def _build_ui(self):
		self.setWindowTitle('Climate Chamber Dashboard')
		self.resize(1280, 760)

		root = QWidget(self)
		outer = QVBoxLayout(root)

		status_frame = QFrame(root)
		status_frame.setFrameShape(QFrame.StyledPanel)
		status_grid = QGridLayout(status_frame)

		self.mode_label = QLabel('Mode: --', status_frame)
		self.temp_label = QLabel('Temp: -- C', status_frame)
		self.setp_label = QLabel('Setpoint: -- C', status_frame)
		self.air_label = QLabel('Air: --', status_frame)
		self.dryer_label = QLabel('Dryer: --', status_frame)
		self.warn_label = QLabel('Warnings: --', status_frame)
		self.alarm_label = QLabel('Alarms: --', status_frame)

		status_grid.addWidget(self.mode_label, 0, 0)
		status_grid.addWidget(self.temp_label, 0, 1)
		status_grid.addWidget(self.setp_label, 0, 2)
		status_grid.addWidget(self.air_label, 1, 0)
		status_grid.addWidget(self.dryer_label, 1, 1)
		status_grid.addWidget(self.warn_label, 1, 2)
		status_grid.addWidget(self.alarm_label, 1, 3)

		button_row = QHBoxLayout()
		self.stop_button = QPushButton('Stop Viewer', status_frame)
		self.refresh_button = QPushButton('Refresh Status', status_frame)
		button_row.addWidget(self.stop_button)
		button_row.addWidget(self.refresh_button)
		status_grid.addLayout(button_row, 2, 0, 1, 4)

		self.stop_button.clicked.connect(self._on_stop_clicked)
		self.refresh_button.clicked.connect(self._refresh_status_only)

		self.figure = Figure(figsize=(12, 6), dpi=100)
		self.canvas = FigureCanvas(self.figure)
		self.axis_status = self.figure.add_subplot(2, 1, 1)
		self.axis_temp = self.figure.add_subplot(2, 1, 2, sharex=self.axis_status)

		self.airline, = self.axis_status.plot([], [], color='red', marker='o', linewidth=2, markersize=3, label='Compr. air')
		self.dryline, = self.axis_status.plot([], [], color='blue', marker='^', linewidth=1.5, markersize=3, label='Dryer')
		self.templine, = self.axis_temp.plot([], [], color='crimson', marker='o', linewidth=2, markersize=3, label='Temperature')
		self.setpline, = self.axis_temp.plot([], [], color='dimgray', marker='.', linewidth=1, markersize=3, label='Target temp.')

		self.axis_status.set_yticks([0, 1])
		self.axis_status.set_yticklabels(['OFF', 'ON'])
		self.axis_status.set_ylim(-0.2, 1.2)
		self.axis_status.legend(loc='center left')
		self.axis_status.grid(which='major', linewidth=0.3)

		self.axis_temp.set_ylabel(r"Temperature [$^\circ$C]")
		self.axis_temp.legend(loc='upper left')
		self.axis_temp.grid(which='major', linewidth=0.3)

		outer.addWidget(status_frame)
		outer.addWidget(self.canvas)
		outer.setStretch(0, 1)
		outer.setStretch(1, 3)
		self.setCentralWidget(root)
		self._redraw_plot()

	def _refresh_status_only(self):
		mode = getRunStatusSafe(self.chamber)
		self.mode_label.setText('Mode: %s' % mode)

		try:
			n_warnings = checkActiveWarnings(self.chamber, type=2)
			n_alarms = checkActiveWarnings(self.chamber, type=1)
		except Exception:
			n_warnings = 0
			n_alarms = 0
		self.warn_label.setText('Warnings: %d' % n_warnings)
		self.alarm_label.setText('Alarms: %d' % n_alarms)

	def _on_stop_clicked(self):
		self.close()

	def _poll_once(self):
		if self.stop_at and datetime.datetime.now() >= self.stop_at:
			self.timer.stop()
			self.close()
			return

		try:
			now = datetime.datetime.now()
			temp = self.chamber.getTemp()
			setp = self.chamber.getSetp()
			air = self.chamber.getAir()
			dry = self.chamber.getDryer()
			run = 0
		except SimServCommandError as err:
			warning(str(err))
			self.timer.stop()
			return
		except Exception as err:
			warning('Unexpected monitor error: %s' % err)
			self.timer.stop()
			return

		self.tvals.append(now)
		self.tempvals.append(temp)
		self.setpvals.append(setp)
		self.airvals.append(air)
		self.dryvals.append(dry)
		self.runvals.append(run)
		self.logger.writerow([now.strftime(self.tformat), temp, setp, air, dry, run])
		self.logfile.flush()

		self.temp_label.setText('Temp: %.3f C' % temp)
		self.setp_label.setText('Setpoint: %.3f C' % setp)
		self.air_label.setText('Air: %s' % ('ON' if air == 1 else 'OFF'))
		self.dryer_label.setText('Dryer: %s' % ('ON' if dry == 1 else 'OFF'))
		self._refresh_status_only()
		self._redraw_plot()

	def _redraw_plot(self):
		if not self.tvals:
			self.canvas.draw_idle()
			return

		self.templine.set_data(self.tvals, self.tempvals)
		self.setpline.set_data(self.tvals, self.setpvals)
		self.airline.set_data(self.tvals, self.airvals)
		self.dryline.set_data(self.tvals, self.dryvals)

		tmax = self.tvals[-1]
		tmin = tmax - datetime.timedelta(seconds=self.twidth)
		self.axis_status.set_xlim(tmin, tmax + datetime.timedelta(seconds=0.15 * self.twidth))

		ymin = min(self.ymin, min(self.tempvals), min(self.setpvals))
		ymax = max(self.ymax, max(self.tempvals), max(self.setpvals))
		if ymax - ymin < 2.0:
			ymax += 1.0
			ymin -= 1.0
		self.axis_temp.set_ylim(ymin, ymax)

		setTimeAxisMinorLocators(self.axis_temp, self.twidth)
		self.axis_temp.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 12]))
		self.axis_temp.xaxis.set_minor_formatter(mdates.DateFormatter('%H:%M:%S'))
		self.axis_temp.xaxis.set_major_formatter(mdates.DateFormatter('%d/%m'))
		self.canvas.draw_idle()

	def closeEvent(self, event):
		try:
			self.timer.stop()
		except Exception:
			pass
		try:
			self.logfile.close()
		except Exception:
			pass
		event.accept()


def run_monitor_dashboard(chamber, **kwargs):
	app = QApplication.instance() or QApplication([])
	dashboard = MonitorDashboard(chamber, **kwargs)
	dashboard.show()
	app.exec_()
