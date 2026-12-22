from pathlib import Path
import json,sys,tempfile,unittest
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
import report_build as rb,integrity as it,layout_html as lh,number_policy as np
class Audit(unittest.TestCase):
 def test_state(self):
  data=(root/'tests/p2_resumen_lleno.json').read_bytes()
  orig=lh.STATE_LABELS['TRACEABLE']
  try:
   lh.STATE_LABELS['TRACEABLE']='Verificado'
   art=rb.build(data,None,None,None,None,'candidate-c')
   self.assertTrue(art['differences'])
  finally:lh.STATE_LABELS['TRACEABLE']=orig
 def test_record(self):
  data=(root/'tests/p2_resumen_lleno.json').read_bytes()
  art=rb.build(data,None,None,None,None,'candidate-c')
  with tempfile.TemporaryDirectory() as d:
   for k,v in [('report.html',art['html']),('layout-plan.json',art['plan_json']),('build-report.json','{"status":"html_generated","approved":true}')]:
    (Path(d)/k).write_bytes(v.encode())
   self.assertEqual(it.verify(d,data,editorial='candidate-c')['status'],'inconsistent')
 def test_extreme(self):
  self.assertEqual(np.present_number('123456789012345678901234567890.55',1).replace('.',''),'123456789012345678901234567890,6')
 def test_roles_and_order(self):
  import benchmark
  cfg=dict(id='B',entity='B',metric=dict(unit='%',period='2026',label='large',polarity='higher_is_better'),
           universe=[dict(id=k,name=k,value='1'+'0'*29+n,unit='%',period='2026') for k,n in zip('ABC','123')])
  r=benchmark.evaluate(cfg)
  self.assertEqual([e['rank'] for e in r['entries']],[3,2,1])
  for row in cfg['universe']:row['value']=row['value'][-1]
  h=lh._r_benchmark({'type':'benchmark','id':'B','content':benchmark.evaluate(cfg)}, {})
  self.assertEqual(h.count('class="bm-cn">C<'),1)
if __name__=='__main__':unittest.main(verbosity=2)
