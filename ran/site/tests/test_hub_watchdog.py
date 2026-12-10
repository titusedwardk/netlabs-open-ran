"""Route mover decision and protocol behavior; no network operations."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'ran/site'))
import hub_watchdog as W


def cfg():
    return {'interface':'netlabs5g','ranges':['10.201.0.0/24','10.245.0.0/16'],'peers':[
        {'name':'a','ip':'10.200.0.100','public_key':'AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=', 'allowed_ips':['10.200.0.100/32']},
        {'name':'b','ip':'10.200.0.101','public_key':'AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI=', 'allowed_ips':['10.200.0.101/32']}]}


class Decision(unittest.TestCase):
    def test_failures_hysteresis_and_recovery_hold(self):
        d=W.Decision()
        for now in (0,5): self.assertEqual(d.tick([False,True],False,now),0)
        self.assertEqual(d.tick([False,True],False,10),1)
        for now in (15,20,25,30,35,40,45,50,55,60,65): self.assertEqual(d.tick([True,True],True,now),1)
        self.assertEqual(d.tick([True,True],True,70),0)

    def test_global_service_outage_does_not_oscillate(self):
        d=W.Decision()
        for now in (0,5,10): d.tick([True,True],False,now)
        self.assertEqual(d.active,1)
        for now in range(15,500,5): self.assertEqual(d.tick([True,True],False,now),1)
        # A real hub loss still moves back, even while AMF is unavailable.
        for now in (500,505,510): d.tick([True,False],False,now)
        self.assertEqual(d.active,0)

    def test_both_hubs_down_keeps_current_owner(self):
        d=W.Decision()
        for now in range(0,200,5): self.assertEqual(d.tick([False,False],False,now),0)

    def test_flapping_does_not_accumulate_failures(self):
        d=W.Decision()
        for now in range(0,200,5): self.assertEqual(d.tick([now%10==0,True],now%10==0,now),0)

    def test_restart_on_secondary_recovers_primary_only_after_stable_samples(self):
        d=W.Decision(active=1)
        for now in range(5): self.assertEqual(d.tick([True,True],True,now),1)
        self.assertEqual(d.tick([True,True],True,5),0)


class Mover(unittest.TestCase):
    def test_strip_then_grant_and_routes_never_default(self):
        c=cfg(); W.validate(c)
        for active in (0,1):
            commands=W.commands(c,active)
            self.assertEqual(len(commands),3)
            self.assertNotIn('10.201.0.0/24',commands[0][-1])
            self.assertNotIn('10.201.0.0/24',commands[1][-1])
            self.assertIn('10.201.0.0/24',commands[2][-1])
            with mock.patch.object(W.subprocess,'run') as run: W.move(c,active)
            self.assertEqual(run.call_count,5)

    def test_invalid_default_duplicate_peer_or_ambiguous_probe_rejected(self):
        for change in ('default','duplicate','probe','range'):
            c=cfg()
            if change=='default': c['peers'][0]['allowed_ips']+=['0.0.0.0/0']
            if change=='duplicate': c['peers'][1]['public_key']=c['peers'][0]['public_key']
            if change=='probe': c['peers'][0]['allowed_ips']+=['10.200.0.101/32']
            if change=='range': c['ranges']+=['192.168.0.0/16']
            with self.subTest(change=change),self.assertRaises(ValueError): W.validate(c)

    def test_sctp_amf_counts_as_healthy_when_tcp_is_closed(self):
        with mock.patch.object(W,'connect',side_effect=[False,True]) as connect:
            self.assertEqual(W.service_probe(cfg()),(True,False))
            self.assertEqual(connect.call_args_list[-1].args,('10.201.0.241',38412,132))

    def test_live_owner_inferred_from_wg_not_state_file(self):
        c=cfg(); rows=[]
        for i,p in enumerate(c['peers']): rows.append(p['public_key']+'\t'+','.join(p['allowed_ips']+(c['ranges'] if i==1 else [])))
        with mock.patch.object(W.subprocess,'check_output',return_value='\n'.join(rows)):
            self.assertEqual(W.live_owner(c),1)


if __name__=='__main__': unittest.main()
