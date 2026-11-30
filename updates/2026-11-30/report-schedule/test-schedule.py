#!/usr/bin/env python3
"""Offline checks for report timing, missing data, serialization, and sequencing."""
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

spec=importlib.util.spec_from_file_location('schedule',Path(__file__).with_name('report-schedule.py'))
s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)

class Checks(unittest.TestCase):
    def test_dst_and_catchup(self):
        for day,hours in [('2026-03-08',15),('2026-11-01',17)]:
            d,a,b=s.night_window(datetime.fromisoformat(day+'T18:00:00+00:00'),'science')
            self.assertEqual((b-a).total_seconds()/3600,hours)
        d,a,b=s.night_window(datetime.fromisoformat('2026-11-30T16:00:00+00:00'),'science')
        self.assertEqual(str(d),'2026-11-29') # Most recent scheduled 1 p.m. when boot catches up before today's 1 p.m.
        d,a,b=s.night_window(datetime.fromisoformat('2026-11-30T18:00:00+00:00'),'science')
        self.assertEqual(str(d),'2026-11-30')
        self.assertEqual(a.isoformat(),'2026-11-29T22:00:00+00:00')
        self.assertEqual(b.isoformat(),'2026-11-30T14:00:00+00:00')

    def test_sequential_and_missing_input(self):
        def stream(n):return dict(target_night_detections=n,file_errors=[],future_timestamp_rows=0)
        calls=[]
        out=s.run_reports(Path('/nonexistent'),{'general':stream(0),'bright':stream(0)},lambda u:calls.append(u) or 0)
        self.assertEqual(calls,['rubin-morning-research.service'])
        self.assertEqual([r['status'] for r in out],['awaiting_data','awaiting_data','generated'])
        calls=[]
        out=s.run_reports(Path('/nonexistent'),{'general':stream(2),'bright':stream(3)},lambda u:calls.append(u) or 0)
        self.assertEqual(calls,[r[1] for r in s.REPORTS])
        self.assertTrue(all(r['status']=='generated' for r in out))

    def test_failure_visible(self):
        stream=dict(target_night_detections=1,file_errors=[],future_timestamp_rows=0)
        out=s.run_reports(Path('/nonexistent'),{'general':stream,'bright':stream},lambda u:1)
        self.assertTrue(all(r['status']=='failed' for r in out))
        self.assertIn('AWAITING',s.overall_state({'general':dict(stream,target_night_detections=0)}))
        self.assertIn('ATTENTION',s.overall_state({'general':dict(stream,file_errors=[{}])}))

    def test_stub_and_banner(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);sub=root/'run';sub.mkdir()
            page=sub/'index.html';page.write_text('<main><h1>Generated OLD DATE</h1></main>')
            latest=root/'latest.html';latest.write_text('<a href="run/index.html">Latest</a>')
            self.assertEqual(s.actual_report(latest),page)
            s.banner(page,'AWAITING DATA <safe>')
            s.banner(page,'AWAITING DATA <safe>')
            text=page.read_text()
            self.assertEqual(text.count('<!-- RUBIN_SCHEDULE_STATUS -->'),1)
            self.assertIn('Generated OLD DATE',text)
            self.assertIn('&lt;safe&gt;',text)
            latest.write_text('<a href="../../escape.html">Latest</a>')
            self.assertEqual(s.actual_report(latest),latest)

    def test_observation_times_not_file_dates(self):
        from astropy.time import Time
        from fastavro import writer
        schema={'type':'record','name':'Alert','fields':[{'name':'diaSource','type':{'type':'record','name':'Source','fields':[
            {'name':'diaSourceId','type':'long'},{'name':'midpointMjdTai','type':'double'},
            {'name':'timeWithdrawnMjdTai','type':'double'}]}}]}
        now=datetime.fromisoformat('2026-11-30T18:00:00+00:00')
        _,a,b=s.night_window(now,'science')
        def packet(sid,utc,withdrawn=0):return dict(diaSource=dict(diaSourceId=sid,midpointMjdTai=float(Time(utc,scale='utc').tai.mjd),timeWithdrawnMjdTai=withdrawn))
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            with (root/'freshly-written.avro').open('wb') as f:
                writer(f,schema,[packet(1,'2026-11-28T03:00:00'),packet(2,'2026-11-30T03:00:00'),
                                 packet(2,'2026-11-30T03:00:00'),packet(3,'2026-11-30T04:00:00',61375)])
            out=s.inspect_stream(root,a,b,now)
            self.assertEqual(out['target_night_detections'],1)
            self.assertEqual(out['distinct_detections'],2)
            self.assertTrue(out['latest_observation_utc'].startswith('2026-11-30T03'))
            with (root/'broken.avro').open('wb') as f:f.write(b'not an avro file')
            out=s.inspect_stream(root,a,b,now)
            self.assertEqual(len(out['file_errors']),1)

class InstallationChecks(unittest.TestCase):
    def exercise(self, fail_health=False):
        from unittest.mock import patch
        import contextlib, io
        spec=importlib.util.spec_from_file_location('installer',Path(__file__).with_name('install.py'))
        installer=importlib.util.module_from_spec(spec);spec.loader.exec_module(installer)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            python=root/'rubin-live/venv/bin/python';python.parent.mkdir(parents=True);python.touch()
            states={u:dict(enabled='enabled',active='active') for u in installer.LEGACY+[installer.STOP]}
            calls=[];failed=False
            def fake(*args,check=True):
                nonlocal failed
                calls.append(args)
                op=args[0]
                if op=='show':
                    return 'loaded' if '--property=LoadState' in args else 'inactive'
                if op in ('is-enabled','is-active'):
                    key='enabled' if op=='is-enabled' else 'active'
                    return states.get(args[1],{}).get(key,'not-found' if key=='enabled' else 'inactive')
                if op in ('enable','disable'):
                    unit=args[-1];states.setdefault(unit,{})['enabled']='enabled' if op=='enable' else 'disabled'
                    if '--now' in args:states[unit]['active']='active' if op=='enable' else 'inactive'
                if op in ('start','restart','stop'):
                    if fail_health and 'rubin-health-check.service' in args and op=='start' and not failed:
                        failed=True;raise RuntimeError('injected health startup failure')
                    for unit in args[1:]:
                        if not unit.startswith('--'):states.setdefault(unit,{})['active']='inactive' if op=='stop' else 'active'
                return ''
            with patch.object(Path,'home',return_value=root),patch.object(installer,'command',side_effect=fake), \
                 patch.object(installer.subprocess,'run',return_value=SimpleNamespace(returncode=0)), \
                 patch.object(installer.sys,'argv',['install.py']),contextlib.redirect_stdout(io.StringIO()):
                if fail_health:
                    with self.assertRaises(RuntimeError):installer.main()
                    self.assertFalse((root/'rubin-live/operations/report-schedule.py').exists())
                    for unit in installer.LEGACY:self.assertEqual(states[unit]['enabled'],'enabled')
                else:
                    installer.main()
                    config=root/'.config/systemd/user'
                    self.assertIn('13:00:00 America/New_York',(config/'rubin-science-report.timer').read_text())
                    self.assertIn('09:00:00 America/New_York',(config/'rubin-health-check.timer').read_text())
                    self.assertIn('< 13',(config/'rubin-quasar-collector-window.service.d/report-at-one.conf').read_text())
                    for unit in installer.LEGACY:self.assertEqual(states[unit]['enabled'],'disabled')
                    self.assertFalse(any('rubin-collector.service' in call for call in calls))
                    backup=next((root/'Downloads').glob('rubin-schedule-backup-*'))
                    installer.restore(backup)
                    for unit in installer.LEGACY:self.assertEqual(states[unit]['enabled'],'enabled')
                    self.assertFalse((root/'rubin-live/operations/report-schedule.py').exists())

    def test_install_and_restore(self):self.exercise()
    def test_failure_rolls_back(self):self.exercise(fail_health=True)

if __name__=='__main__':unittest.main()
