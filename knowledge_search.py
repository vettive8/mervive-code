"""Mervive Code knowledge search. Returns passages only, without online fallback."""
from pathlib import Path
import argparse, json, re, sqlite3, time

def evidence(folder, query, lesson='', limit=12, kind=''):
    path=(Path(folder)/'Index'/'academy.sqlite').resolve()
    if not path.is_relative_to(Path(folder).resolve()) or not path.is_file():
        raise ValueError('Open a knowledge folder with Index/academy.sqlite.')
    terms=re.findall(r'[^\W_]+',query.casefold())
    if len(terms)>24:raise ValueError('Use at most 24 words.')
    limit=max(1,min(100,limit))
    if not terms and not lesson:return []
    phrase=query.strip().startswith('"') and query.strip().endswith('"')
    expression='"'+' '.join(terms)+'"' if phrase else ' AND '.join('"'+s+'"' for s in terms)
    db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=1)
    try:
        db.execute('pragma trusted_schema=off')
        db.execute('pragma query_only=on')
        end=time.monotonic()+6
        db.set_progress_handler(lambda: int(time.monotonic()>end),10000)
        db.row_factory=sqlite3.Row
        sql='SELECT p.id,p.lesson,l.course,l.title,p.kind,p.source,p.locator,p.body,l.origin,l.source AS original FROM '
        sql+=('search JOIN passages p ON p.id=search.rowid' if terms else 'passages p')+' JOIN lessons l ON l.id=p.lesson WHERE 1'
        params=[]
        if terms:
            sql+=' AND search MATCH ?'
            params.append(expression)
        if lesson:
            sql+=" AND (p.lesson=? OR (p.kind='transcript' AND p.lesson=(SELECT canonical FROM lessons WHERE id=?)))"
            params.extend([lesson,lesson])
        if kind:
            sql+=' AND p.kind=?'
            params.append(kind)
        sql+=(' ORDER BY rank' if terms else ' ORDER BY p.id')+' LIMIT ?'
        params.append(min(500,limit*8))
        results=[];seen=set()
        for r in db.execute(sql,params):
            if r['body'] in seen:continue
            seen.add(r['body'])
            results.append(dict(r))
            if len(results)>=limit:break
        return results
    finally:db.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('query',nargs='?',default='')
    parser.add_argument('--lesson',default='')
    parser.add_argument('--kind',choices=['lesson','transcript','resource'],default='')
    parser.add_argument('--limit',type=int,default=5)
    args=parser.parse_args()
    rows=evidence(Path(__file__).parent,args.query,args.lesson,args.limit,args.kind)
    print(json.dumps({'status':'evidence' if rows else 'no matching Academy evidence','passages':rows},indent=2))
