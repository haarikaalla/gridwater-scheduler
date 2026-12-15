"""Command-line entry points."""
import argparse
import json
from .experiment import run


def main():
    parser=argparse.ArgumentParser(description='GridWater reproducible scheduling simulator')
    sub=parser.add_subparsers(dest='command',required=True)
    smoke=sub.add_parser('smoke',help='Offline synthetic end-to-end verification')
    smoke.add_argument('--output',default='runs/smoke')
    exp=sub.add_parser('run',help='Run explicit experiment config')
    exp.add_argument('--config',required=True);exp.add_argument('--output',required=True)
    exp.add_argument('--scenario',help='Validated directory from prepare_public_data.py')
    args=parser.parse_args()
    if args.command=='smoke':
        config={'seeds':[0],'days':38,'test_days':1,'jobs_per_day':8,'train_days':10,
                'policies':['deterministic','joint-risk','joint-cache','cooperative','adaptive-power','oracle']}
        rows=run(config,args.output)
    else:
        with open(args.config) as f:config=json.load(f)
        rows=run(config,args.output,args.scenario)
    print(f'Completed {len(rows)} runs in {args.output}; outputs are simulations.')

if __name__=='__main__':main()
