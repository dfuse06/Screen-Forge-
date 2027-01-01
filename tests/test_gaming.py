import unittest
import threading
import time
from unittest.mock import patch
from PIL import ImageChops
from screen_forge.gaming import frame_metrics, command, host_ping, presentmon_path, game_window, game_target, capture_error, DEFAULT_PING_HOST, GamingMonitor, present_counts, lcd_frame_rate, experimental_fps_enabled
from screen_forge.adlx_fps import frame_sample
from screen_forge.factory import create_factory
from screen_forge.layers import metric_text, responsive_layer, GAMING_KEYS, GAMING_LEGACY_KEYS, gaming_card_box, validate_layer, validate_layers
from screen_forge.themes import render

class GamingTests(unittest.TestCase):
    def test_frame_metrics_separate_swapchains(self):
        header='Application,ProcessID,SwapChainAddress,MsBetweenPresents\n'
        data=header + ''.join('cod.exe,42,a,10\n' for _ in range(100)) + 'cod.exe,42,a,50\n'
        data+= 'cod.exe,42,b,1\n'*5+'other.exe,43,a,1\n'*200+'cod.exe,42,a,NaN\n'
        out=frame_metrics(data,42)
        self.assertAlmostEqual(out['fps'],1000/(1050/101))
        self.assertAlmostEqual(out['fps_low'],1000/30)
        self.assertEqual(frame_metrics(header+'cod.exe,42,a,10\n',42),{})
        self.assertNotIn('fps_low',frame_metrics(header+'cod.exe,42,a,10\n'*15,42))

    def test_command_and_no_implicit_ping(self):
        cmd=command('PresentMon.exe',42)
        self.assertIn('--process_id',cmd);self.assertIn('--v1_metrics',cmd)
        self.assertNotIn('--stop_existing_session',cmd)
        diagnostic=command('PresentMon.exe',None,8)
        self.assertNotIn('--process_id',diagnostic)
        self.assertEqual(diagnostic[diagnostic.index('--timed')+1],'8')
        with patch('screen_forge.gaming.subprocess.run') as run:
            self.assertIsNone(host_ping(''));self.assertIsNone(host_ping('-t'))
            run.assert_not_called()

    def test_diagnostic_counts(self):
        header='Application,ProcessID,SwapChainAddress,MsBetweenPresents\n'
        output='Some message\n'+header+'game.exe,42,a,10\n'*5+'other.exe,99,a,20\n'*2
        self.assertEqual(present_counts(output),[((42,'game.exe'),5),((99,'other.exe'),2)])
        self.assertEqual(present_counts('no data'),[])

    def test_automatic_game_selection(self):
        display=(0,0,2560,1440)
        self.assertTrue(game_window('somegame.exe',display,display))
        self.assertFalse(game_window('chrome.exe',display,display))
        self.assertFalse(game_window('someapp.exe',(0,30,2560,1390),display))
        self.assertTrue(game_window('somegame.exe',(0,0,2560,1390),display,borderless=True))
        self.assertFalse(game_window('game.exe',(10,10,100,100),display,r'D:\SteamLibrary\steamapps\common\Game\game.exe'))
        self.assertTrue(game_window('game.exe',(10,10,1000,700),display,r'D:\SteamLibrary\steamapps\common\Game\game.exe'))
        with patch('screen_forge.gaming.foreground_game',return_value=(42,'somegame.exe')):
            self.assertEqual(game_target(''),(42,'somegame.exe'))
        with patch('screen_forge.gaming.find_game',return_value=99):
            self.assertEqual(game_target('another.exe'),(99,'another.exe'))

    def test_game_target_survives_alt_tab(self):
        previous=(42,'game.exe')
        with patch('screen_forge.gaming.foreground_game',return_value=None), \
             patch('screen_forge.gaming.target_alive',return_value=True), \
             patch('screen_forge.gaming.background_game') as background:
            self.assertEqual(game_target('',previous),previous)
            background.assert_not_called()
        with patch('screen_forge.gaming.foreground_game',return_value=None), \
             patch('screen_forge.gaming.target_alive',return_value=False), \
             patch('screen_forge.gaming.background_game',return_value=(55,'other.exe')):
            self.assertEqual(game_target('',previous),(55,'other.exe'))
        with patch('screen_forge.gaming.foreground_game',return_value=(77,'newgame.exe')):
            self.assertEqual(game_target('',previous),(77,'newgame.exe'))

    def test_capture_permission_and_network_ping(self):
        self.assertIn('ETW permission',capture_error(6,'access denied'))
        with patch('screen_forge.gaming.subprocess.run') as run:
            run.return_value.returncode=0
            run.return_value.stdout='Reply from 1.1.1.1: bytes=32 time=18ms TTL=55'
            self.assertEqual(host_ping(DEFAULT_PING_HOST),18)
            self.assertEqual(run.call_args.args[0][-1],DEFAULT_PING_HOST)
            run.return_value.stdout='Request timed out.'
            self.assertIsNone(host_ping(DEFAULT_PING_HOST))

    def test_network_ping_is_independent_of_frame_capture(self):
        monitor=GamingMonitor.__new__(GamingMonitor)
        monitor.lock=threading.Lock();monitor.enabled=threading.Event();monitor.enabled.set()
        monitor.data={'fps':120};monitor.updated=time.monotonic()-10
        monitor.ping_value=18;monitor.ping_updated=time.monotonic()
        self.assertEqual(monitor.snapshot(),{'host_ping':18})
        monitor.ping_updated-=10
        self.assertEqual(monitor.snapshot(),{})
        monitor.enabled.clear()
        self.assertEqual(monitor.snapshot(),{})

    def test_metrics_units(self):
        self.assertEqual(metric_text('fps',165),'165')
        self.assertEqual(metric_text('frame_ms',6.1),'6.1 ms')
        self.assertEqual(metric_text('gpu_power',230),'230 W')
        self.assertEqual(metric_text('gpu_hotspot',90),'90°C')
        self.assertEqual(metric_text('host_ping',None),'—')
        self.assertEqual(metric_text('frame_ms',6.1,True),'~6.1 ms')
        self.assertEqual(metric_text('gpu_fan',1350),'1350 RPM')
        self.assertEqual(metric_text('gpu_fan',0),'0 RPM')

    def test_upgrade_old_gaming_card(self):
        theme=create_factory('Gaming Dashboard')
        current=next(layer for layer in theme.layers if layer['metric']=='gpu_fan')
        old=dict(current,metric='fps_low',layout_role='gaming_fps_low',label='1% LOW')
        self.assertEqual(validate_layer(old),current)
        self.assertEqual(validate_layer(dict(old,layout_role=''))['metric'],'fps_low')
        self.assertEqual(responsive_layer(validate_layer(old),480,1280),responsive_layer(current,480,1280))

    def test_reorder_only_untouched_factory_grid(self):
        theme=create_factory('Gaming Dashboard')
        legacy=[dict(layer,**gaming_card_box(GAMING_LEGACY_KEYS.index(layer['metric'])))
                if layer['kind']=='Metric' else dict(layer) for layer in theme.layers]
        migrated=validate_layers(legacy)
        for layer in migrated:
            if layer['kind']=='Metric':
                self.assertEqual({k:layer[k] for k in ('x','y','w','h')},gaming_card_box(GAMING_KEYS.index(layer['metric'])))
        moved=next(layer for layer in legacy if layer['kind']=='Metric' and layer['metric']=='fps')
        moved['x']=1
        self.assertEqual(validate_layers(legacy),[validate_layer(layer) for layer in legacy])
        self.assertEqual(GAMING_KEYS[::4],('fps','frame_ms','host_ping'))
        self.assertEqual(GAMING_KEYS[1::4],('gpu_temp','gpu_hotspot','gpu_fan'))
        self.assertEqual(GAMING_KEYS[2::4],('gpu','vram','gpu_power'))
        self.assertEqual(GAMING_KEYS[3::4],('cpu_temp','cpu','ram'))

    def test_driver_fps_freshness_and_lcd_budget(self):
        fps,marker=frame_sample((1000,165),None,1)
        self.assertEqual(fps,165)
        self.assertEqual(frame_sample((1000,165),marker,5)[0],None)
        self.assertEqual(frame_sample((2000,150),marker,5)[0],150)
        self.assertIsNone(frame_sample((3000,0),marker,5)[0])
        self.assertIsNone(frame_sample(None,marker,5)[0])
        self.assertEqual(lcd_frame_rate(15,True),5)
        self.assertEqual(lcd_frame_rate(15,False),15)
        with patch.dict('os.environ',{'SCREEN_FORGE_EXPERIMENTAL_FPS':''}):
            self.assertFalse(experimental_fps_enabled())
        with patch.dict('os.environ',{'SCREEN_FORGE_EXPERIMENTAL_FPS':'1'}):
            self.assertTrue(experimental_fps_enabled())

    def test_dashboard_responsive(self):
        theme=create_factory('Gaming Dashboard')
        self.assertEqual({x['metric'] for x in theme.layers if x['kind']=='Metric'},set(GAMING_KEYS))
        for size in ((1280,480),(480,1280),(320,240)):
            a=render(theme,size=size,metrics={},animation_time=0)
            b=render(theme,size=size,metrics={'fps':165,'frame_ms':6.1,'gpu_temp':70,'cpu_temp':60},animation_time=0)
            self.assertIsNotNone(ImageChops.difference(a,b).getbbox())
            for layer in theme.layers:
                layer=responsive_layer(layer,*size)
                self.assertLessEqual(layer['x']+layer['w'],100)
                self.assertLessEqual(layer['y']+layer['h'],100)

if __name__=='__main__':unittest.main()
