import unittest
from screen_forge.sensor_worker import cpu_candidates, choose_cpu_temperature, select_metrics, valid

def device(typ,name,temps):
    return {"type":typ,"name":name,"sensors":[{"type":"Temperature","name":k,"value":v} for k,v in temps.items()]}

class CPUSources(unittest.TestCase):
    def test_prefers_tctl(self):
        c=cpu_candidates([device("Cpu","Ryzen 9 9900X",{"Core (Tctl/Tdie)":54,"CPU Die (Average)":50,"CPU CCD1":60})])
        name,value=choose_cpu_temperature(c)
        self.assertIn("Tctl/Tdie",name)
        self.assertEqual(value,54)

    def test_zero_unavailable_and_helper_fallback(self):
        rows=[device("Cpu","Ryzen",{"Core (Tctl/Tdie)":0})]
        c=cpu_candidates(rows)
        self.assertNotIn("cpu_temp",select_metrics(rows))
        self.assertEqual(choose_cpu_temperature(c),(None,None))
        c["LCD helper: CPU temperature"]={"value":57,"priority":40}
        self.assertEqual(choose_cpu_temperature(c),("LCD helper: CPU temperature",57))

    def test_manual_board_source_only_and_gpu_not_cpu(self):
        c=cpu_candidates([device("Cpu","Ryzen",{"Core (Tctl/Tdie)":0,"CPU CCD1":60}),
                          device("Motherboard","ASUS",{"CPU":42,"VRM":53}),
                          device("GpuAmd","Radeon",{"GPU Core":39})])
        self.assertEqual(len(c),3)
        self.assertEqual(choose_cpu_temperature(c),(None,None))
        name=next(k for k in c if k.startswith("Motherboard:"))
        self.assertEqual(choose_cpu_temperature(c,name),(name,42))
        self.assertEqual(choose_cpu_temperature(c,"missing"),("missing",None))
        name=next(k for k in c if "Tctl" in k)
        self.assertEqual(choose_cpu_temperature(c,name),(name,None))

    def test_invalid_values(self):
        for v in (None,0,False,float("nan"),float("inf"),151):
            self.assertIsNone(valid(v,"Temperature"))
        self.assertEqual(valid(0,"Load"),0)
