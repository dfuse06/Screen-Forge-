import unittest
from screen_forge.sensor_worker import select_metrics

def dev(typ,name,*values):
    return dict(type=typ,name=name,sensors=[dict(type=t,name=n,value=v) for t,n,v in values])
class Mapping(unittest.TestCase):
    def test_discrete_gpu_and_cpu(self):
        x=select_metrics([
            dev("Cpu","AMD Ryzen 9 9900X",("Temperature","Core (Tctl/Tdie)",58)),
            dev("GpuAmd","AMD Radeon Graphics",("Temperature","GPU Core",32),("Load","GPU Core",1)),
            dev("GpuAmd","AMD Radeon RX 9070 XT",("Temperature","GPU Core",56),("Temperature","GPU Hot Spot",78),("Load","GPU Core",69))])
        self.assertEqual(x,dict(cpu_temp=58,gpu_temp=56,gpu=69,gpu_hotspot=78))
    def test_no_fake_edge(self):
        self.assertEqual(select_metrics([dev("GpuAmd","RX 9070 XT",("Temperature","GPU Hot Spot",90),("Load","GPU Core",None))]),{"gpu_hotspot":90})
    def test_bad_reading(self):
        self.assertEqual(select_metrics([dev("Cpu","AMD",("Temperature","Core (Tctl/Tdie)",float("nan")))]),{})
    def test_gpu_fan_rpm(self):
        for rpm in (0,1450):
            with self.subTest(rpm=rpm):
                metrics=select_metrics([dev("GpuAmd","RX 9070 XT",("Fan","GPU Fan",rpm))])
                self.assertEqual(metrics['gpu_fan'],rpm)
        self.assertNotIn('gpu_fan',select_metrics([dev("GpuAmd","RX 9070 XT",("Fan","GPU Fan",None))]))
if __name__=="__main__":unittest.main()
