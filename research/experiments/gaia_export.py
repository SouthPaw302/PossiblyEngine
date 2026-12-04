"""Gaia Sky VOTable adapter: file-level interoperability, not live renderer verification."""
import sys,json,math,xml.etree.ElementTree as ET
from pathlib import Path
def export(path):
 s=json.loads(Path(path).read_text());assert s["schema"]=="possibly.gaia.v0"
 root=ET.Element("VOTABLE",{"version":"1.3","xmlns":"http://www.ivoa.net/xml/VOTable/v1.3"})
 table=ET.SubElement(ET.SubElement(root,"RESOURCE"),"TABLE")
 ET.SubElement(table,"DESCRIPTION").text=f'Gaia {s["release"]}; distance estimated by inverse parallax; ESA/Gaia/DPAC'
 for name,dtype,unit,ucd in [("name","char","","meta.id;meta.main"),("ra","double","deg","pos.eq.ra;meta.main"),("dec","double","deg","pos.eq.dec;meta.main"),("dist","double","pc","pos.distance"),("pmra","double","mas/yr","pos.pm;pos.eq.ra"),("pmdec","double","mas/yr","pos.pm;pos.eq.dec")]:
  attrs={"name":name,"datatype":dtype,"ucd":ucd}
  if unit:attrs["unit"]=unit
  if dtype=="char":attrs["arraysize"]="*"
  ET.SubElement(table,"FIELD",attrs)
 td=ET.SubElement(ET.SubElement(table,"DATA"),"TABLEDATA")
 for x in s["stars"]:
  o=x["observation"];row=ET.SubElement(td,"TR")
  for v in [f'Gaia {s["release"]} {x["source_id"]}',o["ra"],o["dec"],x["distance_pc_estimate"],o.get("pmra",""),o.get("pmdec","")]:
   ET.SubElement(row,"TD").text=str(v)
 out=Path(path).with_name("gaia_sky.vot");ET.ElementTree(root).write(out,encoding="utf-8",xml_declaration=True)
 parsed=ET.parse(out);assert len(parsed.findall(".//{*}TR"))==len(s["stars"])
 print(json.dumps({"votable_rows":len(s["stars"]),"release":s["release"],"native_gaia_sky_runtime_tested":False}))
if __name__=="__main__":export(sys.argv[1])
