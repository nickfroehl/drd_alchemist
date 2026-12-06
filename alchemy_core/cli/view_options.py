"""Shared interface-boundary lens selection; no core algorithm depends on CLI args."""
from pathlib import Path
from alchemy_core.catalog_access import CatalogAccess, Lens, DEFAULT_DATABASE
from alchemy_core.discovery import DiscoveryProfile


def add_view_arguments(parser):
    parser.add_argument('--database',type=Path,default=DEFAULT_DATABASE)
    parser.add_argument('--lens',choices=['full','hide_unknown','opaque_unknown'],default='full')
    parser.add_argument('--discovery-profile',type=Path)
    parser.add_argument('--opaque-key',type=Path,help='Private file containing raw HMAC key bytes (at least 16)')


def selected_view(args):
    profile=DiscoveryProfile.loads(args.discovery_profile.read_text(encoding='utf8')) if args.discovery_profile else None
    key=args.opaque_key.read_bytes() if args.opaque_key else None
    return CatalogAccess.from_sqlite(args.database).view(Lens(args.lens,profile,key))
