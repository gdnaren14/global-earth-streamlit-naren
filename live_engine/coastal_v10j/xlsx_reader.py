import zipfile,xml.etree.ElementTree as E,re
N={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
def xlsx(path):
 with zipfile.ZipFile(path) as z:
  shared=[]
  if 'xl/sharedStrings.xml' in z.namelist():
   shared=[''.join(t.text or '' for t in x.findall('.//m:t',N)) for x in E.fromstring(z.read('xl/sharedStrings.xml'))]
  sheets=E.fromstring(z.read('xl/workbook.xml')).find('m:sheets',N)
  rels={r.attrib['Id']:r.attrib['Target'].lstrip('/') for r in E.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
  out={}
  for sh in sheets:
   target=rels[sh.attrib['{'+N['r']+'}id']];target=target if target.startswith('xl/') else 'xl/'+target
   rows=[]
   for row in E.fromstring(z.read(target)).findall('.//m:row',N):
    outrow={}
    for c in row.findall('m:c',N):
     k=re.match(r'^([A-Z]+)',c.attrib['r']).group(1);v=c.find('m:v',N);t=c.attrib.get('t')
     if t=='inlineStr':value=''.join(x.text or '' for x in c.findall('.//m:t',N))
     elif v is None:continue
     elif t=='s':value=shared[int(v.text)]
     else:
      try:value=float(v.text)
      except (ValueError,TypeError):value=v.text
     outrow[k]=value
    if outrow:rows.append(outrow)
   out[sh.attrib['name']]=rows
 return out
