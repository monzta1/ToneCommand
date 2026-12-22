"""Opt-in passive modifier labels, no allocation, source SET or app registration."""
import mido
from fm9 import protocol as shared
from fm9.device import ReadOnly
from . import protocol
from .live_observation import LiveReader,ObservationOutput

FIELDS=(0,10,17)


def display_query(slot,field):
    if type(slot) is not int or slot not in range(1,33) or type(field) is not int or field not in FIELDS:
        raise ValueError('Choose modifier slot1-32 and Source, Auto Engage or channel scope')
    return protocol.envelope(1,[16,0,*shared.encode14(slot+2),*shared.encode14(field)])


def passive_query(frame):
    if (type(frame) not in (tuple,list) or len(frame)!=14 or frame[0]!=240 or frame[-1]!=247
            or not protocol.valid_reply(frame[1:-1]) or tuple(frame[5:8])!=(1,16,0)):
        return False
    slot=shared.decode14(*frame[8:10])-2;field=shared.decode14(*frame[10:12])
    return slot in range(1,33) and field in FIELDS and tuple(frame)==tuple(display_query(slot,field))


def parse_display(data,query):
    if (type(data) not in (tuple,list) or len(data)!=58 or not passive_query(query) or not protocol.valid_reply(data)
            or data[4]!=1 or tuple(data[5:11])!=tuple(query[6:12])
            or list(data[18:20])!=[32,0] or list(data[52:-1])!=[0]*5):
        return None
    bits=''.join(f'{b:07b}' for b in data[20:52])
    raw=bytes(int(bits[i:i+8],2) for i in range(0,224,8))
    return raw.split(b'\0',1)[0].decode('ascii',errors='strict').strip() if b'\0' in raw else None


class ModifierOutput(ObservationOutput):
    """The additional direct-output exception is only the exact passive GET."""
    def send(self,message):
        frame=tuple(message.bytes()) if message.type=='sysex' else ()
        if passive_query(frame):
            self.guard.check(1)
            return self._port.send(mido.Message('sysex',data=frame[1:-1]))
        return super().send(message)


class ModifierReader(LiveReader):
    @staticmethod
    def _output(port,chassis):return ModifierOutput(port,chassis)

    def _send(self,frame):
        if passive_query(frame):return self.outp.send(mido.Message('sysex',data=frame[1:-1]))
        return super()._send(frame)

    def observe(self,slots):
        if (type(slots) not in (tuple,list) or not 1<=len(slots)<=32
                or any(type(n) is not int or n not in range(1,33) for n in slots)
                or len(set(slots))!=len(slots)):
            raise ValueError('Explicit unique modifier slots1-32 required')
        with self._lock:
            before=self.capture();state=before.data();records=[]
            for slot in slots:
                words=state['modifiers'][slot-1]
                if len(words)!=25:raise ValueError('Unknown modifier layout; no interpretation')
                labels={}
                for field in FIELDS:
                    query=display_query(slot,field)
                    text=self._request(1,query[6:-2],lambda data,q=query:parse_display(data,q))
                    if text is None:raise ValueError('Incomplete independent modifier display')
                    labels[field]=text
                records.append(dict(slot=slot,words=words,source=labels[0],auto_engage=labels[10],channel_scope=labels[17]))
            if self.capture().data()!=state:raise ValueError('State changed during passive modifier observation')
            return dict(preset=state['preset'],scene=state['scene'],state_digest=before.digest,
                modifiers=records,hardware_written=False,permissions_changed=False,write_qualified=False)
