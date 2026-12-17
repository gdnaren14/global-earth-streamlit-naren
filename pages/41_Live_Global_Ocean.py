from live_engine.page_ui import page
from live_engine.marine_catalog import OCEAN_FIELDS
page(title='Global ocean daily physics',choices=list(OCEAN_FIELDS))
