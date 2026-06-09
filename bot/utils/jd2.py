import myjdapi
from bot.config import JD_EMAIL, JD_PASSWORD, JD_DEVICENAME
from bot.utils.logger import log

class JD2Wrapper:
    def __init__(self):
        self.jd = myjdapi.Myjdapi()
        self.device = None
        self.connected = False
        
    def connect(self):
        if not JD_EMAIL or not JD_PASSWORD:
            log.warning("JDownloader2 credentials not set in config.")
            return False
            
        try:
            self.jd.connect(JD_EMAIL, JD_PASSWORD)
            self.jd.update_devices()
            self.device = self.jd.get_device(JD_DEVICENAME)
            self.connected = True
            log.info(f"Connected to JDownloader2: {JD_DEVICENAME}")
            return True
        except Exception as e:
            log.error(f"Failed to connect to JD2: {e}")
            return False

    def add_links(self, link, path="/downloads"):
        if not self.connected:
            return False
        try:
            self.device.linkgrabber.add_links([{"autostart": True, "links": link, "destinationFolder": path}])
            return True
        except Exception as e:
            log.error(f"Failed to add links to JD2: {e}")
            return False

jd2 = JD2Wrapper()
