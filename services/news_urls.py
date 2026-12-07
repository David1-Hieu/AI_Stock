from urllib.parse import urlsplit,urlunsplit,parse_qsl,urlencode

def canonical_url(value):
 p=urlsplit(str(value or '').strip())
 if p.scheme not in {'http','https'} or not p.hostname:raise ValueError('Invalid article URL')
 host=p.hostname.lower();host=host[4:] if host.startswith('www.') else host
 query=urlencode(sorted((k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if not k.lower().startswith('utm_') and k.lower() not in {'fbclid','gclid'}))
 return urlunsplit(('https',host,p.path or '/',query,''))
