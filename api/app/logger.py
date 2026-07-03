import logging
import sys
from app.config import settings

def setup_logger():
    logger = logging.getLogger("minos-chat")
    
    # Avoid duplicate handlers if already configured
    if logger.handlers:
        return logger
        
    debug_mode = getattr(getattr(settings, "logging", None), "debug", False)
    level = logging.DEBUG if debug_mode else logging.INFO
    
    logger.setLevel(level)
    
    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    
    return logger

logger = setup_logger()
