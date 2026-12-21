
class ZabbixAPIError(Exception):

    def __init__(self, code, message, api_code=None):
        self.code = code
        self.message = message
        self.api_code = api_code
        super().__init__(message)

    def to_dict(self):
        return {"code": self.code,"message": self.message,"api_code": self.api_code}
