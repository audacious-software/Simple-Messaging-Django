# pylint: disable=line-too-long, no-member
# -*- coding: utf-8 -*-

import base64
import importlib
import hashlib
import logging
import json
import os
import traceback

import humanize
import phonenumbers
import pytz
import requests

from nacl.secret import SecretBox
from six import python_2_unicode_compatible

from django.conf import settings
from django.core.checks import Error, Warning, register # pylint: disable=redefined-builtin
from django.db import models
from django.db.models import Q
from django.template import Template, Context
from django.utils import timezone
from django.utils.encoding import smart_str

SIMPLE_MESSAGING_INCOMING_MEDIA_FILE_FOLDER = 'incoming_message_media'
SIMPLE_MESSAGING_OUTGOING_MEDIA_FILE_FOLDER = 'outgoing_message_media'

logger = logging.getLogger(__name__) # pylint: disable=invalid-name

@register()
def check_data_export_parameters(app_configs, **kwargs): # pylint: disable=unused-argument
    errors = []

    if ('simple_messaging_switchboard' in settings.INSTALLED_APPS) is False:
        if hasattr(settings, 'SIMPLE_MESSAGING_COUNTRY_CODE') is False:
            error = Error('SIMPLE_MESSAGING_COUNTRY_CODE parameter not defined', hint='Update configuration to include SIMPLE_MESSAGING_COUNTRY_CODE.', obj=None, id='simple_messaging.E001')
            errors.append(error)

    return errors

@register()
def check_media_upload_protected(app_configs, **kwargs): # pylint: disable=unused-argument
    errors = []

    if 'simple_messaging.W002' in settings.SILENCED_SYSTEM_CHECKS or 'simple_messaging.E002' in settings.SILENCED_SYSTEM_CHECKS:
        return errors

    http_url = 'https://' + settings.ALLOWED_HOSTS[0] + settings.MEDIA_URL + SIMPLE_MESSAGING_INCOMING_MEDIA_FILE_FOLDER

    try:
        response = requests.get(http_url, timeout=300)

        if (200 <= response.status_code < 400) and len(response.text) > 0: # pylint: disable=len-as-condition
            error = Error('Incoming media folder is readable over HTTP', hint='Update webserver configuration to deny read access (' + http_url + ') via HTTP(S).', obj=None, id='simple_messaging.E002')

            errors.append(error)
    except: # pylint: disable=bare-except
        warning = Warning('Unable to connect to %s' % http_url, hint='Verify that the webserver is properly configured.', obj=None, id='simple_messaging.W002') # pylint: disable=consider-using-f-string

        errors.append(warning)

    http_url = 'https://' + settings.ALLOWED_HOSTS[0] + settings.MEDIA_URL + SIMPLE_MESSAGING_OUTGOING_MEDIA_FILE_FOLDER

    try:
        response = requests.get(http_url, timeout=300)

        if (200 <= response.status_code < 400) and len(response.text) > 0: # pylint: disable=len-as-condition
            error = Error('Outgoing media folder is readable over HTTP', hint='Update webserver configuration to deny read access (' + http_url + ') via HTTP(S).', obj=None, id='simple_messaging.E002')

            errors.append(error)
    except: # pylint: disable=bare-except
        warning = Warning('Unable to connect to %s' % http_url, hint='Verify that the webserver is properly configured.', obj=None, id='simple_messaging.W002') # pylint: disable=consider-using-f-string

        errors.append(warning)

    return errors

@register()
def check_media_upload_available(app_configs, **kwargs): # pylint: disable=unused-argument
    errors = []

    folder_path = os.path.join(settings.MEDIA_ROOT, SIMPLE_MESSAGING_INCOMING_MEDIA_FILE_FOLDER)

    if os.path.exists(folder_path) is False:
        error = Error('Raw incoming folder is missing', hint='Verify that the folder for media files (' + folder_path + ') is present on the local filesystem.', obj=None, id='simple_messaging.E003')

        errors.append(error)

    folder_path = os.path.join(settings.MEDIA_ROOT, SIMPLE_MESSAGING_OUTGOING_MEDIA_FILE_FOLDER)

    if os.path.exists(folder_path) is False:
        error = Error('Raw outgoing folder is missing', hint='Verify that the folder for media files (' + folder_path + ') is present on the local filesystem.', obj=None, id='simple_messaging.E003')

        errors.append(error)

    return errors

@register()
def check_messaging_key_default(app_configs, **kwargs): # pylint: disable=unused-argument
    errors = []

    if hasattr(settings, 'SIMPLE_MESSAGING_SECRET_KEY') is False:
        error = Warning('SIMPLE_MESSAGING_SECRET_KEY parameter not defined', hint='Update configuration to include SIMPLE_MESSAGING_SECRET_KEY.', obj=None, id='simple_messaging.W002')
        errors.append(error)
    elif settings.SIMPLE_MESSAGING_SECRET_KEY in ('CHANGEME', ''):
        error = Warning('SIMPLE_MESSAGING_SECRET_KEY parameter set to a default value: "%s"' % settings.SIMPLE_MESSAGING_SECRET_KEY, hint='Update configuration to include SIMPLE_MESSAGING_SECRET_KEY.', obj=None, id='simple_messaging.W003')
        errors.append(error)
    return errors

def decrypt_value(stored_text):
    if hasattr(settings, 'SIMPLE_MESSAGING_SECRET_KEY'):
        key = base64.b64decode(settings.SIMPLE_MESSAGING_SECRET_KEY) # getpass.getpass('Enter secret backup key: ')

        box = SecretBox(key)

        ciphertext = base64.b64decode(stored_text.replace('secret:', '', 1))

        cleartext = box.decrypt(ciphertext)

        return smart_str(cleartext)

    return stored_text

def encrypt_value(cleartext):
    if hasattr(settings, 'SIMPLE_MESSAGING_SECRET_KEY'):
        key = base64.b64decode(settings.SIMPLE_MESSAGING_SECRET_KEY) # getpass.getpass('Enter secret backup key: ')

        box = SecretBox(key)

        uft8_bytes = cleartext.encode('utf-8')

        ciphertext = box.encrypt(uft8_bytes)

        return 'secret:' + smart_str(base64.b64encode(ciphertext))

    return cleartext

class OutgoingMessagesManager(models.Manager): # pylint: disable=too-few-public-methods
    def messages_to_destination(self, destination, lookup_key=None, as_of=None, since=None, include_unsent=True, **kwargs): # pylint:disable=too-many-arguments, too-many-branches, too-many-positional-arguments
        found = []

        hash_prefix = ''

        if hasattr(settings, 'SIMPLE_MESSAGING_LOOKUP_HASH_PREFIX'):
            hash_prefix = settings.SIMPLE_MESSAGING_LOOKUP_HASH_PREFIX

        hash_obj = hashlib.sha256()
        hash_obj.update(('%s%s' % (hash_prefix, destination)).encode('utf-8'))

        hash_lookup = hash_obj.hexdigest()

        query = Q(lookup_key=None)

        if lookup_key is not None:
            query = query | Q(lookup_key=lookup_key)
        else:
            query = query | Q(lookup_key=hash_lookup)

        if as_of is not None:
            query = query & Q(sent_date__lte=as_of)

        if since is not None:
            if include_unsent:
                query = query & Q(send_date__gte=since)
            else:
                query = query & Q(sent_date__gte=since)

        if len(kwargs) > 0: # pylint: disable=len-as-condition
            query = query & Q(**kwargs)

        message_query = self.filter(query)

        if include_unsent is False:
            message_query = message_query.exclude(sent_date=None)

        for message in message_query:
            if message.lookup_key is None:
                message_destination = message.current_destination()

                if destination == message_destination:
                    message.lookup_key = hash_lookup
                    message.save()

                    if message.sent_date is None:
                        message.sent_date = message.send_date

                    found.append(message)

            elif message.lookup_key == hash_lookup:
                found.append(message)

                if message.sent_date is None:
                    message.sent_date = message.send_date

        return sorted(found, key=lambda message: message.sent_date)

@python_2_unicode_compatible
class OutgoingMessage(models.Model): # pylint: disable=too-many-instance-attributes
    objects = OutgoingMessagesManager()

    destination = models.CharField(max_length=256)

    reference_id = models.IntegerField(null=True, blank=True)

    send_date = models.DateTimeField()
    sent_date = models.DateTimeField(null=True, blank=True)

    message = models.TextField(max_length=(1024 * 1024)) # pylint: disable=superfluous-parens

    errored = models.BooleanField(default=False)

    transmission_metadata = models.TextField(blank=True, null=True)
    message_metadata = models.TextField(blank=True, null=True)

    lookup_key = models.CharField(max_length=1024, null=True, blank=True, db_index=True)

    labels = models.TextField(max_length=(1024 * 1024), null=True, blank=True)

    def add_reactions(self, reactions, when, message_identifier=None):
        metadata = {}

        if (self.message_metadata in ('', None)) is False:
            try:
                metadata = json.loads(self.message_metadata)
            except json.JSONDecodeError:
                pass
            except json.UnicodeDecodeError:
                pass

        reactions = metadata.get('reactions', {})

        if message_identifier is None:
            message_identifier = when.isoformat()

        reactions[message_identifier] = {
            'reactions': reactions,
            'when': when.isoformat()
        }

        metadata['reactions'] = reactions

        self.message_metadata = json.dumps(metadata, indent=2)
        self.save()

    def __str__(self):
        send_date = self.send_date.astimezone(pytz.timezone(settings.TIME_ZONE))
        message = self.message

        if len(message) > 64:
            message = '%s%s' % (message[:64], '...')

        return '%s (PK: %d, %s)' % (message, self.pk, send_date.strftime('%c'))

    def fetch_labels(self):
        if self.labels is None or self.labels.strip() == '':
            return []

        return self.labels.split('|')

    def add_label(self, label):
        if label is None or label.strip() == '':
            return

        existing = self.fetch_labels()

        if (label in existing) is False:
            existing.append(label)

            self.labels = '|'.join(existing)

            self.save()

    def clear_label(self, label):
        existing = self.fetch_labels()

        if (label in existing) is False:
            existing.remove(label)

            self.labels = '|'.join(existing)

            self.save()

    def fetch_message(self, metadata=None, skip_url_metadata=False): # pylint: disable=dangerous-default-value, too-many-branches
        tokens = self.current_message().split(' ')

        current_message = self.current_message()

        if metadata is None:
            metadata = {}

        if skip_url_metadata is False: # pylint: disable=too-many-nested-blocks
            xmit_metadata = {}

            if self.transmission_metadata is not None and self.transmission_metadata != '':
                xmit_metadata = json.loads(self.transmission_metadata)

            shorten_metadata = {}

            tokens = current_message.replace('\n', ' ').replace('\r', ' ').split(' ')

            tokens.sort(key=lambda token: len(token), reverse=True) # pylint: disable=unnecessary-lambda

            for token in tokens: # pylint: disable=too-many-nested-blocks
                if token.lower().startswith('http://') or token.lower().startswith('https://'):
                    short_url = None
                    long_url = token

                    for app in settings.INSTALLED_APPS:
                        try:
                            shorten_module = importlib.import_module('.simple_messaging_api', package=app)

                            shorten_metadata.update(shorten_module.fetch_short_url_metadata(self))
                        except ImportError:
                            pass
                        except AttributeError:
                            pass

                    for app in settings.INSTALLED_APPS:
                        if short_url is None:
                            try:
                                shorten_module = importlib.import_module('.simple_messaging_api', package=app)

                                shorten_metadata.update(metadata)

                                short_url = shorten_module.shorten_url(long_url, metadata=shorten_metadata)
                            except ImportError:
                                pass
                            except AttributeError:
                                pass
                            except: # pylint: disable=bare-except
                                traceback.print_exc()

                    if short_url is not None:
                        while long_url in current_message:
                            current_message = current_message.replace(long_url, short_url)

            xmit_metadata.update(shorten_metadata)

            self.transmission_metadata = json.dumps(xmit_metadata, indent=2)

        template = Template(current_message)

        context = Context(metadata)

        current_message = template.render(context)

        self.message = current_message
        self.save()

        return self.message

    def current_destination(self):
        if self.destination is not None and self.destination.startswith('secret:'):
            return decrypt_value(self.destination).strip()

        return self.destination

    def update_destination(self, new_destination, force=False):
        if force is False and new_destination == self.current_destination():
            return # Same as current - don't add

        if hasattr(settings, 'SIMPLE_MESSAGING_SECRET_KEY'):
            encrypted_dest = encrypt_value(new_destination)

            self.destination = encrypted_dest
        else:
            self.destination = new_destination

        self.save()

    def encrypt_destination(self):
        if self.destination.startswith('secret:') is False:
            self.update_destination(self.destination, force=True)

    def current_message(self):
        if self.message is not None and self.message.startswith('secret:'):
            try:
                return u'{}'.format(decrypt_value(self.message).decode('utf-8')) # pylint: disable=redundant-u-string-prefix
            except AttributeError:
                return decrypt_value(self.message)

        return self.message

    def update_message(self, new_message, force=False):
        if force is False and new_message == self.current_message():
            return # Same as current - don't add

        if hasattr(settings, 'SIMPLE_MESSAGING_SECRET_KEY'):
            encrypted_message = encrypt_value(new_message)

            self.message = encrypted_message
        else:
            self.message = new_message

        self.save()

    def encrypt_message(self):
        if self.message.startswith('secret:') is False:
            self.update_message(self.message, force=True)

    def transmit(self): # pylint: disable=too-many-branches, too-many-statements
        if self.sent_date is not None:
            raise Exception('Message (pk=' + str(self.pk) + ') already transmitted on ' + self.sent_date.isoformat() + '.') # pylint: disable=broad-exception-raised

        self.sent_date = timezone.now() # Saving early to avoid accidental duplicate sends.
        self.save()

        for app in settings.INSTALLED_APPS:
            try:
                message_module = importlib.import_module('.simple_messaging_api', package=app)

                message_module.update_message_metadata(self)
            except ImportError:
                pass
            except AttributeError:
                pass

        try: # pylint: disable=too-many-nested-blocks
            processed = False
            processed_metadata = {}

            for app in settings.INSTALLED_APPS:
                if processed is False:
                    try:
                        response_module = importlib.import_module('.simple_messaging_api', package=app)

                        metadata = response_module.process_outgoing_message(self)

                        if metadata is not None:
                            processed_metadata.update(metadata)

                            if self.errored is False:
                                processed = True
                            else:
                                break
                    except ImportError:
                        pass
                    except AttributeError:
                        pass

            transmission_metadata = {}

            if self.transmission_metadata is not None and self.transmission_metadata.strip() != '':
                transmission_metadata = json.loads(self.transmission_metadata)

            self.sent_date = timezone.now()

            transmission_metadata.update(processed_metadata)

            if processed is False:
                self.errored = True

                if len(processed_metadata) == 0: # pylint: disable=len-as-condition
                    transmission_metadata['error'] = 'No processor found for message.'
                else:
                    if ('error' in transmission_metadata) is False:
                        transmission_metadata['error'] = 'Error in processing message. (0001)'

            self.transmission_metadata = json.dumps(transmission_metadata, indent=2)

            self.save()

        except: # pylint: disable=bare-except
            self.errored = True

            transmission_metadata = {}

            if self.transmission_metadata is not None and self.transmission_metadata.strip() != '':
                transmission_metadata = json.loads(self.transmission_metadata)

                if ('error' in transmission_metadata) is False:
                    transmission_metadata['error'] = 'Error in processing message. (0002)'

            transmission_metadata['traceback'] = traceback.format_exc().splitlines()

            self.transmission_metadata = json.dumps(transmission_metadata, indent=2)

            self.save()

    def media_urls(self):
        urls = []

        for media_file in self.media.all().order_by('index'):
            try:
                urls.append(('%s%s' % (settings.SITE_URL, media_file.content_file.url), media_file.content_type))
            except ValueError:
                pass

        return urls

class OutgoingMessageMedia(models.Model):
    message = models.ForeignKey(OutgoingMessage, related_name='media', on_delete=models.CASCADE)

    index = models.IntegerField(default=0)

    content_file = models.FileField(upload_to='outgoing_message_media', null=True, blank=True)
    content_type = models.CharField(max_length=128, default='application/octet-stream')

class IncomingMessagesManager(models.Manager): # pylint: disable=too-few-public-methods
    def messages_from_sender(self, sender, lookup_key=None, as_of=None, since=None, **kwargs):
        found = []

        hash_prefix = ''

        if hasattr(settings, 'SIMPLE_MESSAGING_LOOKUP_HASH_PREFIX'):
            hash_prefix = settings.SIMPLE_MESSAGING_LOOKUP_HASH_PREFIX

        hash_obj = hashlib.sha256()
        hash_obj.update(('%s%s' % (hash_prefix, sender)).encode('utf-8'))

        hash_lookup = hash_obj.hexdigest()

        query = Q(lookup_key=None)

        if lookup_key is not None:
            query = query | Q(lookup_key=lookup_key)
        else:
            query = query | Q(lookup_key=hash_lookup)

        if as_of is not None:
            query = query & Q(receive_date__lte=as_of)

        if since is not None:
            query = query & Q(receive_date__gte=since)

        if len(kwargs) > 0: # pylint: disable=len-as-condition
            query = query & Q(**kwargs)

        message_query = self.filter(query)

        for message in message_query:
            if message.lookup_key is None:
                message_sender = message.current_sender()

                if sender == message_sender:
                    message.lookup_key = hash_lookup
                    message.save()

                    found.append(message)

            elif message.lookup_key == hash_lookup:
                found.append(message)

        return sorted(found, key=lambda message: message.receive_date)

@python_2_unicode_compatible
class IncomingMessage(models.Model):
    objects = IncomingMessagesManager()

    sender = models.CharField(max_length=256)
    recipient = models.CharField(max_length=256)

    receive_date = models.DateTimeField()

    message = models.TextField(max_length=1024)

    transmission_metadata = models.TextField(blank=True, null=True)

    lookup_key = models.CharField(max_length=1024, null=True, blank=True, db_index=True)

    labels = models.TextField(max_length=(1024 * 1024), null=True, blank=True)

    def __str__(self):
        receive_date = self.receive_date.astimezone(pytz.timezone(settings.TIME_ZONE))
        message = self.message

        if len(message) > 64:
            message = '%s%s' % (message[:64], '...')

        return '%s (PK: %d, %s)' % (message, self.pk, receive_date.strftime('%c'))

    def fetch_labels(self):
        if self.labels is None or self.labels.strip() == '':
            return []

        return self.labels.split('|')

    def add_label(self, label):
        if label is None or label.strip() == '':
            return

        existing = self.fetch_labels()

        if (label in existing) is False:
            existing.append(label)

            self.labels = '|'.join(existing)

            self.save()

    def clear_label(self, label):
        existing = self.fetch_labels()

        if (label in existing) is False:
            existing.remove(label)

            self.labels = '|'.join(existing)

            self.save()

    def current_message(self):
        if self.message is not None and self.message.startswith('secret:'):
            return decrypt_value(self.message)

        return self.message

    def update_message(self, new_message, force=False):
        if force is False and new_message == self.current_message():
            return # Same as current - don't add

        if hasattr(settings, 'SIMPLE_MESSAGING_SECRET_KEY'):
            encrypted_message = encrypt_value(new_message)

            self.message = encrypted_message
        else:
            self.message = new_message

        self.save()

    def encrypt_message(self):
        if self.message.startswith('secret:') is False:
            self.update_message(self.message, force=True)

    def current_sender(self):
        current_sender = None

        if self.sender is not None and self.sender.startswith('secret:'):
            current_sender = decrypt_value(self.sender)

        if current_sender is None:
            current_sender = self.sender

        try:
            parsed = phonenumbers.parse(current_sender, settings.PHONE_REGION)

            current_sender = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
        except phonenumbers.NumberParseException:
            pass

        return current_sender

    def update_sender(self, new_sender, force=False, skip_save=False):
        if force is False and new_sender == self.current_sender():
            return # Same as current - don't add

        if hasattr(settings, 'SIMPLE_MESSAGING_SECRET_KEY'):
            encrypted_sender = encrypt_value(new_sender)

            self.sender = encrypted_sender
        else:
            self.sender = new_sender

        if skip_save is False:
            self.save()

    def encrypt_sender(self, skip_save=False):
        if self.sender.startswith('secret:') is False:
            self.update_sender(self.sender, force=True, skip_save=skip_save)

    def media_urls(self):
        urls = []

        for media_file in self.media.all().order_by('index'):
            try:
                urls.append(('%s%s' % (settings.SITE_URL, media_file.content_file.url), media_file.content_type))
            except ValueError:
                pass

        return urls

class IncomingMessageMedia(models.Model):
    message = models.ForeignKey(IncomingMessage, related_name='media', on_delete=models.CASCADE)

    index = models.IntegerField(default=0)

    content_file = models.FileField(upload_to='incoming_message_media', null=True, blank=True)
    content_url = models.CharField(max_length=1024, null=True, blank=True)
    content_type = models.CharField(max_length=128, default='application/octet-stream')

    def __str__(self):
        try:
            return 'Message attachment (%s, %s)' % (self.content_type, humanize.naturalsize(self.content_file.file.size))
        except ValueError:
            pass

        return 'Empty or malformed message attachment (check file permissions)'

@python_2_unicode_compatible
class BlockedSender(models.Model):
    sender = models.CharField(max_length=256)

    blocked = models.DateTimeField()

    notes = models.TextField(blank=True, null=True)

    def __str__(self):
        return '%s' % self.sender

def fetch_messages(direction=None, query=None, destination=None, order='descending', pending=False, exclude_parties=None, upcoming=False, request=None, context=None): # pylint: disable=too-many-arguments, unused-argument, too-many-locals, too-many-branches, too-many-statements, too-many-positional-arguments
    if exclude_parties is None:
        exclude_parties = []

    messages = []

    if upcoming is False and direction in (None, 'incoming'):
        sort = '-receive_date'

        if order == 'ascending':
            sort = 'receive_date'

        message_query = Q(pk__gte=0)

        if query is not None:
            search_query = Q(message__icontains=query)
            search_query = search_query | Q(sender__icontains=query)

            message_query = message_query & search_query

        for incoming in IncomingMessage.objects.filter(message_query).order_by(sort):
            party = incoming.current_sender()

            if (party in exclude_parties) is False:
                messages.append({
                    'direction': 'incoming',
                    'sender': party,
                    'destination': incoming.recipient,
                    'when': incoming.receive_date,
                    'message': incoming.current_message()
                })

    if direction in (None, 'outgoing'):
        sort = '-sent_date'

        if order == 'ascending':
            sort = 'sent_date'

        message_query = Q(pk__gte=0)

        if query is not None:
            search_query = Q(message__icontains=query)
            search_query = search_query | Q(destination__icontains=query)

            message_query = message_query & search_query

        if upcoming is False:
            message_query = message_query & ~Q(sent_date=None)
        else:
            message_query = message_query & Q(sent_date=None)

        for outgoing in OutgoingMessage.objects.filter(message_query).order_by(sort):
            party = outgoing.current_destination()

            if (party in exclude_parties) is False:
                message = {
                    'direction': 'outgoing',
                    'sender': 'system',
                    'destination': outgoing.current_destination(),
                    'when': outgoing.sent_date,
                    'message': outgoing.current_message()
                }

                if upcoming:
                    message['when'] = outgoing.send_date
                    message['upcoming'] = True
                    message['url'] = 'admin:simple_messaging_outgoingmessage_change'
                    message['pk'] = outgoing.pk

                messages.append(message)

    for app in settings.INSTALLED_APPS:
        try:
            message_module = importlib.import_module('.simple_messaging_api', package=app)

            message_module.annotate_view_messages(messages, request=request, context=context)
        except ImportError:
            pass
        except AttributeError:
            pass

    reverse_sort = True

    if order == 'ascending':
        reverse_sort = False

    if query is not None:
        messages = list(filter(lambda msg: query.lower() in '|'.join([str(value).lower() for value in msg.values()]), messages)) # pylint: disable=deprecated-lambda

    messages.sort(key=lambda item: item['when'], reverse=reverse_sort)

    return messages

class DestinationProxy: # pylint: disable=old-style-class
    def __init__(self, identifier=None, destination=None, time_zone=settings.TIME_ZONE):
        self.identifier = identifier
        self.destination = destination
        self.time_zone = time_zone

    def fetch_destination(self):
        return self.destination

    def fetch_identifier(self):
        return self.identifier

    def fetch_tz(self):
        return self.time_zone

def fetch_destination_proxy(identifier):
    proxy = None

    for app in settings.INSTALLED_APPS:
        if proxy is None:
            try:
                messaging_module = importlib.import_module('.simple_messaging_api', package=app)

                proxy = messaging_module.fetch_destination_proxy(identifier)
            except ImportError:
                pass
            except AttributeError:
                pass

    if proxy is None:
        proxy = DestinationProxy(identifier=identifier, destination=identifier)

    return proxy

@python_2_unicode_compatible
class PrecomposedMessage(models.Model):
    message = models.TextField(max_length=(1024 * 1024)) # pylint: disable=superfluous-parens
    label = models.CharField(max_length=256)

    enabled = models.BooleanField(default=True)

    def __str__(self):
        return '%s: %s' % (self.label, self.message)
