# -*- coding: utf-8 -*-
"""Unity 序列化文件读取（对齐 AssetStudio SerializedFile.cs，version>=22）。
纯标准库。头字段大端；Endianess==0 时其后全部小端。"""
import struct

COMMON_STRING = {
    0: "AABB", 5: "AnimationClip", 19: "AnimationCurve", 34: "AnimationState", 49: "Array",
    86: "Base", 131: "BitField", 133: "bool", 138: "char", 142: "ColorRGBA", 152: "Component",
    160: "data", 171: "delegate", 193: "double", 203: "dynamic_array", 214: "FastPropertyName",
    234: "first", 246: "float", 259: "Font", 264: "GameObject", 276: "Generic Mono", 290: "GradientNEW",
    302: "GUID", 315: "GUIStyle", 333: "int", 341: "list", 346: "long long", 362: "map",
    369: "Matrix4x4f", 384: "MonoBehaviour", 400: "MonoScript", 411: "m_ByteSize", 424: "m_Curve",
    434: "m_EditorClassIdentifier", 462: "m_EditorHideFlags", 483: "m_Enabled", 497: "m_ExtensionPtr",
    511: "m_GameObject", 526: "m_Index", 538: "m_IsArray", 552: "m_IsStatic", 566: "m_MetaFlag",
    578: "m_Name", 591: "m_ObjectHideFlags", 612: "m_PrefabInternal", 630: "m_PrefabParentObject",
    652: "m_Script", 667: "m_StaticEditorFlags", 687: "m_Type", 697: "m_Version", 710: "Object",
    719: "pair", 727: "PPtr<Component>", 743: "PPtr<GameObject>", 760: "PPtr<Material>",
    774: "PPtr<MonoBehaviour>", 792: "PPtr<MonoScript>", 808: "PPtr<Object>", 821: "PPtr<Prefab>",
    834: "PPtr<Sprite>", 847: "PPtr<TextAsset>", 861: "PPtr<Texture>", 874: "PPtr<Texture2D>",
    888: "PPtr<Transform>", 903: "Prefab", 913: "Quaternionf", 927: "Rectf", 936: "RectInt",
    947: "RectOffset", 961: "second", 971: "Set", 978: "short", 987: "size", 995: "SInt16",
    1005: "SInt32", 1015: "SInt64", 1025: "SInt8", 1034: "static", 1044: "string", 1054: "TextAsset",
    1067: "Texture", 1078: "Texture2D", 1091: "Transform", 1104: "TypelessData", 1120: "UInt16",
    1130: "UInt32", 1140: "UInt64", 1150: "UInt8", 1159: "unsigned int", 1175: "unsigned long long",
    1197: "unsigned short", 1215: "vector", 1225: "Vector2f", 1237: "Vector3f", 1250: "Vector4f",
    1263: "m_ScriptingClassIdentifier", 1293: "Gradient", 1305: "Type*", 1314: "int2_storage",
    1330: "int3_storage", 1346: "BoundsInt", 1359: "m_CorrespondingSourceObject",
    1390: "m_PrefabInstance", 1410: "m_PrefabAsset", 1427: "FileSize", 1439: "Hash128",
}


class R:
    def __init__(self, b, o=0, le=True):
        self.b = b; self.o = o; self.le = le
    def u8(self):
        v = self.b[self.o]; self.o += 1; return v
    def u16(self):
        v = struct.unpack_from("<H" if self.le else ">H", self.b, self.o)[0]; self.o += 2; return v
    def i16(self):
        v = struct.unpack_from("<h" if self.le else ">h", self.b, self.o)[0]; self.o += 2; return v
    def u32(self):
        v = struct.unpack_from("<I" if self.le else ">I", self.b, self.o)[0]; self.o += 4; return v
    def i32(self):
        v = struct.unpack_from("<i" if self.le else ">i", self.b, self.o)[0]; self.o += 4; return v
    def u64(self):
        v = struct.unpack_from("<Q" if self.le else ">Q", self.b, self.o)[0]; self.o += 8; return v
    def i64(self):
        v = struct.unpack_from("<q" if self.le else ">q", self.b, self.o)[0]; self.o += 8; return v
    def f32(self):
        v = struct.unpack_from("<f" if self.le else ">f", self.b, self.o)[0]; self.o += 4; return v
    def bytes(self, n):
        v = self.b[self.o:self.o + n]; self.o += n; return v
    def cstr(self):
        e = self.b.index(b"\0", self.o)
        s = self.b[self.o:e].decode("utf-8", "replace"); self.o = e + 1; return s
    def align(self, n=4):
        self.o = (self.o + n - 1) & ~(n - 1)


class TypeNode:
    __slots__ = ("version", "level", "flags", "type", "name", "byte_size",
                 "index", "meta_flag", "ref_hash", "_t", "_n")
    def __repr__(self):
        return f"<{self.type} {self.name} lv{self.level}>"


class SerializedType:
    __slots__ = ("class_id", "is_stripped", "script_index", "script_id",
                 "old_hash", "nodes", "string_buffer", "dependencies")


class ObjectInfo:
    __slots__ = ("path_id", "byte_start", "byte_size", "type_id", "class_id", "serialized_type")


class SerializedFile:
    def __init__(self, data):
        self.data = data
        b = data
        r = R(b, 0, le=False)              # 头字段大端
        self.metadata_size = r.u32()
        _file_size32 = r.u32()
        self.version = r.u32()
        _data_off32 = r.u32()
        self.endianess = r.u8()
        r.bytes(3)
        if self.version >= 22:             # LargeFilesSupport
            self.metadata_size = r.u32()
            self.file_size = r.i64()
            self.data_offset = r.i64()
            r.i64()                        # unknown
        else:
            self.file_size = _file_size32
            self.data_offset = _data_off32
        le = (self.endianess == 0)          # 0 = LittleEndian
        r.le = le
        self.unity_version = r.cstr()
        self.target_platform = r.i32() if self.version >= 8 else 0
        self.enable_type_tree = r.u8() if self.version >= 12 else True
        n = r.i32()
        self.types = []
        for _ in range(n):
            self.types.append(self._read_type(r, False))
        if 7 <= self.version < 14:
            self.big_id_enabled = r.i32()
        obj_count = r.i32()
        self.objects = []
        for _ in range(obj_count):
            oi = ObjectInfo()
            if 14 <= self.version:
                r.align(4)                      # AssetStudio: AlignStream() 再读 pathID
                oi.path_id = r.i64()
            else:
                oi.path_id = r.i32()
            oi.byte_start = r.i64() if self.version >= 22 else r.u32()
            oi.byte_start += self.data_offset
            oi.byte_size = r.u32()
            oi.type_id = r.i32()
            st = self.types[oi.type_id]
            oi.serialized_type = st
            oi.class_id = st.class_id
            self.objects.append(oi)
        self.r = r

    def _read_type(self, r, is_ref):
        t = SerializedType()
        t.class_id = r.i32()
        t.is_stripped = bool(r.u8()) if self.version >= 17 else False
        t.script_index = r.i16() if self.version >= 16 else -1
        t.script_id = None; t.old_hash = None
        if self.version >= 12:
            if (is_ref and t.script_index >= 0) or (t.class_id == 114):
                t.script_id = r.bytes(16)
            t.old_hash = r.bytes(16)
        t.nodes = []; t.string_buffer = b""; t.dependencies = None
        if self.enable_type_tree:
            # TypeTreeBlobRead
            count = r.i32(); sbuf_size = r.i32()
            nodes = []
            for _ in range(count):
                nd = TypeNode()
                nd.version = r.u16(); nd.level = r.u8(); nd.flags = r.u8()
                t_off = r.u32(); n_off = r.u32()
                nd.byte_size = r.i32(); nd.index = r.i32(); nd.meta_flag = r.i32()
                nd.ref_hash = r.u64() if self.version >= 19 else 0
                nd._t = t_off; nd._n = n_off
                nodes.append(nd)
            buf = r.bytes(sbuf_size)
            t.string_buffer = buf
            def s(off):
                if (off & 0x80000000) == 0:
                    e = buf.index(b"\0", off)
                    return buf[off:e].decode("utf-8", "replace")
                key = off & 0x7FFFFFFF
                return COMMON_STRING.get(key, str(key))
            for nd in nodes:
                nd.type = s(nd._t); nd.name = s(nd._n)
            t.nodes = nodes
            if self.version >= 21:
                deps = r.i32()
                r.bytes(4 * deps)
        return t

    # --- 取对象数据 ---
    def obj_data(self, oi):
        return self.data[oi.byte_start:oi.byte_start + oi.byte_size]

    def ustr(self, rr):
        """Unity 2021 字符串：u32 长度 + UTF-8 字节 + 对齐 4"""
        ln = rr.i32()
        if ln < 0 or rr.o + ln > len(rr.b):
            raise ValueError('bad string len %d at %d' % (ln, rr.o))
        s = rr.b[rr.o:rr.o + ln]
        rr.o += ln
        rr.align(4)
        return s

    def text_asset(self, oi):
        """classID 49 TextAsset: m_Name(ustr) + m_Script(bytes 由 m_Script 长度决定)"""
        d = self.obj_data(oi)
        rr = R(d, 0, le=(self.endianess == 0))
        name = self.ustr(rr).decode('utf-8', 'replace')
        ln = rr.i32()
        return name, d[rr.o:rr.o + ln]
