from .apsrtc import APSRTCIntegrationService
from .tgsrtc import TGSRTCIntegrationService


def integration_for(provider):
    integrations = {
        "APSRTC": APSRTCIntegrationService,
        "TGSRTC": TGSRTCIntegrationService,
    }
    try:
        return integrations[provider]()
    except KeyError as error:
        raise ValueError("Choose APSRTC or TGSRTC.") from error
