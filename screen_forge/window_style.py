"""Keep native window controls while matching the dark application palette."""
import sys
def dark_titlebar(window):
    if sys.platform!="win32":return False
    try:
        import ctypes
        from ctypes import wintypes
        user=ctypes.windll.user32;dwm=ctypes.windll.dwmapi
        user.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT]
        user.GetAncestor.restype=wintypes.HWND
        hwnd=user.GetAncestor(window.winfo_id(),2)
        if not hwnd:return False
        set_attr=dwm.DwmSetWindowAttribute
        set_attr.argtypes=[wintypes.HWND,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]
        set_attr.restype=ctypes.c_long
        def attr(index,value):
            v=ctypes.c_uint32(value)
            return set_attr(hwnd,index,ctypes.byref(v),ctypes.sizeof(v))==0
        enabled=attr(20,1) or attr(19,1)
        # COLORREF is 0x00bbggrr. Unsupported attributes harmlessly fail.
        attr(35,0x00191010);attr(36,0x00FAEFF3);attr(34,0x00402D2F)
        return enabled
    except (AttributeError,OSError,TypeError,ValueError):return False

def style_native(window):
    # Real HWND is created after the Tk window is mapped.
    window.after_idle(lambda:dark_titlebar(window))
    window.bind("<Map>",lambda e:dark_titlebar(window) if e.widget==window else None,add="+")
