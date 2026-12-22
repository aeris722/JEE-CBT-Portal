import argparse

from app import provision

parser = argparse.ArgumentParser()
parser.add_argument("email")
parser.add_argument(
    "--owner",
    action="store_true",
    help="Only the performance report owner may hold this role",
)
args = parser.parse_args()
provision(args.email, args.owner)
