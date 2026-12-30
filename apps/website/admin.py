from apps.core.admin_tools import register_all

from .models import Enquiry, Post, Service, SiteSettings

register_all(Enquiry, Post, Service, SiteSettings)
