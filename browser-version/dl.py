import sys,pyarrow.dataset as ds,pyarrow.fs as fs,pyarrow.compute as pc,pyarrow.parquet as pq,time
from concurrent.futures import ThreadPoolExecutor
import os
R='overturemaps-us-west-2/release/2026-12-16.0/theme=%s/type=%s/'
T=dict(building='buildings',building_part='buildings',segment='transportation',connector='transportation',infrastructure='base',land='base',land_use='base',water='base',place='places',division_area='divisions')
s3=fs.S3FileSystem(anonymous=True,region='us-west-2',proxy_options=os.environ.get('HTTPS_PROXY') or None,tls_ca_file_path=os.path.expanduser('~/.ccr/ca-bundle.crt'))
w,s,e,n=-74.035,40.692,-73.900,40.885
f=(pc.field('bbox','xmin')<e)&(pc.field('bbox','xmax')>w)&(pc.field('bbox','ymin')<n)&(pc.field('bbox','ymax')>s)
t=sys.argv[1];t0=time.time()
d=ds.dataset(R%(T[t],t),filesystem=s3)
tb=d.to_table(filter=f)
pq.write_table(tb,os.path.expanduser('~/data/%s.pq'%t));print(t,tb.num_rows,round(time.time()-t0))
