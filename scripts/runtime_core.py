"""mGBA libretro binding adapted from InitialD capture_runtime.py; no game-specific offsets."""
import argparse
import hashlib
import ctypes as C
import json
import struct
import sys
from pathlib import Path
from gba3dkit.png import write_rgba_png
from gba3dkit.graphics import decode_palette, decode_tiles, decode_mode3, decode_mode4, decode_mode5
class Game(C.Structure):
    _fields_ = [('path', C.c_char_p), ('data', C.c_void_p), ('size', C.c_size_t), ('meta', C.c_char_p)]
class System(C.Structure):
    _fields_ = [('name', C.c_char_p), ('version', C.c_char_p), ('extensions', C.c_char_p), ('fullpath', C.c_bool), ('block_extract', C.c_bool)]
class Desc(C.Structure):
    _fields_ = [('flags', C.c_uint64), ('ptr', C.c_void_p), ('offset', C.c_size_t), ('start', C.c_size_t), ('select', C.c_size_t), ('disconnect', C.c_size_t), ('length', C.c_size_t), ('addrspace', C.c_char_p)]
class Map(C.Structure):
    _fields_ = [('descs', C.POINTER(Desc)), ('count', C.c_uint)]
class Geometry(C.Structure):
    _fields_ = [('base_width', C.c_uint), ('base_height', C.c_uint), ('max_width', C.c_uint), ('max_height', C.c_uint), ('aspect_ratio', C.c_float)]
class Timing(C.Structure):
    _fields_ = [('fps', C.c_double), ('sample_rate', C.c_double)]
class Screen(C.Structure):
    _fields_ = [('geometry', Geometry), ('timing', Timing)]
class Variable(C.Structure):
    _fields_ = [('key', C.c_char_p), ('value', C.c_char_p)]

class Core:
    def __init__(self, path, rom):
        self.lib = C.CDLL(str(Path(path).resolve()))
        self.maps = {}
        self.keys = 0
        self.video = None
        self.sound = None
        self.pixel_format = 0
        self.directory = str(Path(path).resolve().parent).encode()
        self.options = {}
        self.callbacks = [
            C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p)(self.environment),
            C.CFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_uint, C.c_size_t)(self.refresh),
            C.CFUNCTYPE(None, C.c_int16, C.c_int16)(lambda l,r: None),
            C.CFUNCTYPE(C.c_size_t, C.c_void_p, C.c_size_t)(self.play),
            C.CFUNCTYPE(None)(lambda: None),
            C.CFUNCTYPE(C.c_int16, C.c_uint, C.c_uint, C.c_uint, C.c_uint)(lambda p,d,i,k: int(bool(self.keys & (1 << k))) if k<16 else 0),
        ]
        for name, cb in zip(['environment','video_refresh','audio_sample','audio_sample_batch','input_poll','input_state'], self.callbacks):
            setter = getattr(self.lib, 'retro_set_'+name)
            setter.argtypes = [type(cb)]
            setter.restype = None
            setter(cb)
        for name in ('init', 'run', 'unload_game', 'deinit'):
            function = getattr(self.lib, 'retro_' + name)
            function.argtypes = []
            function.restype = None
        self.lib.retro_get_system_info.argtypes = [C.POINTER(System)]
        self.lib.retro_get_system_info.restype = None
        self.lib.retro_init()
        system = System()
        self.lib.retro_get_system_info(C.byref(system))
        self.version = [system.name.decode(), system.version.decode()]
        print('CORE', self.version, flush=True)
        self.rom = C.create_string_buffer(Path(rom).read_bytes())
        info = Game(str(Path(rom).resolve()).encode(), C.cast(self.rom,C.c_void_p), len(self.rom)-1, None)
        self.lib.retro_load_game.restype = C.c_bool
        self.lib.retro_load_game.argtypes = [C.POINTER(Game)]
        if not self.lib.retro_load_game(C.byref(info)):
            raise RuntimeError('mGBA could not load the ROM')
        self.lib.retro_serialize_size.restype = C.c_size_t
        self.lib.retro_serialize_size.argtypes = []
        self.lib.retro_serialize.argtypes = [C.c_void_p, C.c_size_t]
        self.lib.retro_unserialize.argtypes = [C.c_void_p, C.c_size_t]
        self.lib.retro_serialize.restype = C.c_bool
        self.lib.retro_unserialize.restype = C.c_bool
    def environment(self, cmd, ptr):
        cmd &= ~0x10000
        if cmd in (9,30,31):
            C.cast(ptr,C.POINTER(C.c_char_p))[0] = self.directory
            return True
        if cmd == 10:
            self.pixel_format=C.cast(ptr,C.POINTER(C.c_int))[0]
            return self.pixel_format in (0,1,2)
        if cmd == 36:
            mm = C.cast(ptr,C.POINTER(Map)).contents
            for i in range(mm.count):
                d=mm.descs[i]
                if d.ptr and d.length:
                    self.maps[d.start]=(d.ptr+d.offset,d.length)
            return True
        if cmd == 16:
            vs=C.cast(ptr,C.POINTER(Variable)); i=0
            while vs[i].key:
                self.options[vs[i].key]=vs[i].value.split(b'; ',1)[-1].split(b'|')[0]
                i+=1
            return True
        if cmd == 15:
            var=C.cast(ptr,C.POINTER(Variable)).contents
            if var.key in self.options:
                var.value=self.options[var.key]
                return True
            return False
        if cmd == 17:
            C.cast(ptr,C.POINTER(C.c_bool))[0]=False
            return True
        if cmd == 3:
            C.cast(ptr,C.POINTER(C.c_bool))[0]=True
            return True
        if cmd in (18,37): return True
        if cmd == 52:
            C.cast(ptr,C.POINTER(C.c_uint))[0]=0
            return True
        return False
    def refresh(self, ptr,w,h,pitch):
        if ptr:
            self.video=(C.string_at(ptr,h*pitch),w,h,pitch,self.pixel_format)
    def play(self, ptr, count):
        if self.sound is not None:
            self.sound.append(C.string_at(ptr, 4*count))
        return count
    def keep_sound(self):
        """Keep the sound from now on, thrown away until then; what was kept is dropped."""
        self.sound = []
    def take_sound(self):
        """The sound since the last call: signed 16-bit, left then right, `sound_rate()` a second."""
        kept, self.sound = b''.join(self.sound), []
        return kept
    def sound_rate(self):
        screen = Screen()
        self.lib.retro_get_system_av_info.argtypes = [C.POINTER(Screen)]
        self.lib.retro_get_system_av_info.restype = None
        self.lib.retro_get_system_av_info(C.byref(screen))
        return screen.timing.sample_rate
    def read(self,address,length):
        for start,(ptr,n) in self.maps.items():
            if start<=address and address+length<=start+n:
                return C.string_at(ptr+address-start,length)
        raise ValueError(hex(address))
    def screenshot(self,path):
        data,w,h,pitch,fmt=self.video
        out=bytearray()
        for y in range(h):
            for x in range(w):
                if fmt==1:
                    v=struct.unpack_from('<I',data,y*pitch+x*4)[0]
                    rgb=((v>>16)&255,(v>>8)&255,v&255)
                else:
                    v=struct.unpack_from('<H',data,y*pitch+x*2)[0]
                    rgb=(((v>>11)&31)*255//31,((v>>5)&63)*255//63,(v&31)*255//31) if fmt==2 else (((v>>10)&31)*255//31,((v>>5)&31)*255//31,(v&31)*255//31)
                out.extend((*rgb,255))
        write_rgba_png(path,w,h,bytes(out))
    def save(self,path):
        n=self.lib.retro_serialize_size(); buf=C.create_string_buffer(n)
        if not self.lib.retro_serialize(buf,n):
            raise RuntimeError('mGBA could not serialize the current state')
        Path(path).write_bytes(buf.raw)
    def load(self,path):
        buf=C.create_string_buffer(Path(path).read_bytes())
        if not self.lib.retro_unserialize(buf,len(buf)-1):
            raise RuntimeError('mGBA rejected the savestate; check core build and ROM')




