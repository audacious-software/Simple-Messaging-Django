# pylint: disable=no-member, len-as-condition
# coding: utf-8

import json
import math
import re

import nltk
import six

from django.conf import settings

ADD_EMOJI_REACT_PATTERNS = (
    '^Reacted |EMOJI| to “.*”$',
    '^|EMOJI| to “.*”$',
)

REMOVE_EMOJI_REACT_PATTERNS = (
    '^Removed |EMOJI| from “.*”$',
)

def byte_len(string_obj):
    return len(six.ensure_binary(string_obj, encoding='utf-16'))

def split_by_paragraphs(original_text, target_bundle_size, max_bundle_size):
    bundles = []

    paragraphs = original_text.split('\n\n')

    current_bundle = ''

    for paragraph in paragraphs:
        if byte_len(paragraph) >= max_bundle_size:
            return None

        if current_bundle == '':
            current_bundle = paragraph
        else:
            updated_bundle = '%s\n\n%s' % (current_bundle, paragraph.strip())

            if byte_len(updated_bundle) > target_bundle_size:
                bundles.append(current_bundle)

                current_bundle = paragraph
            else:
                current_bundle = updated_bundle

    if byte_len(current_bundle) > 0:
        bundles.append(current_bundle)

    return bundles

def split_by_lines(original_text, target_bundle_size, max_bundle_size):
    bundles = []

    lines = original_text.split('\n')

    current_bundle = ''

    for line in lines:
        if byte_len(line) >= max_bundle_size:
            return None

        if current_bundle == '':
            current_bundle = line
        else:
            updated_bundle = '%s\n%s' % (current_bundle, line.strip())

            if byte_len(updated_bundle) > target_bundle_size:
                bundles.append(current_bundle)

                current_bundle = line
            else:
                current_bundle = updated_bundle

    if byte_len(current_bundle) > 0:
        bundles.append(current_bundle)

    return bundles

def split_by_sentences(original_text, target_bundle_size, max_bundle_size):
    bundles = []

    sentences = nltk.tokenize.sent_tokenize(original_text)

    current_bundle = ''

    for sentence in sentences:
        if byte_len(sentence) >= max_bundle_size:
            return None

        if current_bundle == '':
            current_bundle = sentence
        else:
            updated_bundle = '%s %s' % (current_bundle, sentence.strip())

            if byte_len(updated_bundle) > target_bundle_size:
                bundles.append(current_bundle)

                current_bundle = sentence
            else:
                current_bundle = updated_bundle

    if byte_len(current_bundle) > 0:
        bundles.append(current_bundle)

    return bundles

def split_by_space(original_text, target_bundle_size, max_bundle_size):
    bundles = []

    tokens = original_text.split(' ')

    current_bundle = ''

    for token in tokens:
        if byte_len(token) >= max_bundle_size:
            return None

        if current_bundle == '':
            current_bundle = token
        else:
            updated_bundle = '%s %s' % (current_bundle, token)

            if len(updated_bundle) > target_bundle_size:
                bundles.append(current_bundle)

                current_bundle = token
            else:
                current_bundle = updated_bundle

    if byte_len(current_bundle) > 0:
        bundles.append(current_bundle)

    return bundles

def split_by_character(original_text, target_bundle_size, max_bundle_size):
    bundles = []

    index = 0

    while (index + target_bundle_size) < max_bundle_size:
        bundles.append(original_text[index:(index + target_bundle_size)])

        index += target_bundle_size

    bundles.append(original_text[index:])

    return bundles

def split_into_bundles(original_text, bundle_size=None): # pylint: disable=too-many-return-statements
    if bundle_size is None:
        if hasattr(settings, 'SIMPLE_MESSAGING_SPLIT_BUNDLE_SIZE'):
            bundle_size = settings.SIMPLE_MESSAGING_SPLIT_BUNDLE_SIZE
        else:
            bundle_size = 1000

    original_text = six.ensure_text(original_text, encoding='utf-8')

    if byte_len(original_text) <= bundle_size:
        return [original_text]

    bundle_count = math.ceil(float(byte_len(original_text)) / bundle_size)

    target_bundle_size = math.ceil(float(byte_len(original_text)) / bundle_count)

    original_text = original_text.replace('\r', '\n')

    while '\n\n\n' in original_text:
        original_text = original_text.replace('\n\n\n', '\n\n')

    paragraph_bundles = split_by_paragraphs(original_text, target_bundle_size, bundle_size)

    if paragraph_bundles is not None:
        return paragraph_bundles

    line_bundles = split_by_lines(original_text, target_bundle_size, bundle_size)

    if line_bundles is not None:
        return line_bundles

    sentence_bundles = split_by_sentences(original_text, target_bundle_size, bundle_size)

    if sentence_bundles is not None:
        return sentence_bundles

    space_bundles = split_by_space(original_text, target_bundle_size, bundle_size)

    if space_bundles is not None:
        return space_bundles

    character_bundles = split_by_character(original_text, target_bundle_size, bundle_size)

    if character_bundles is not None:
        return character_bundles

    return [original_text]

def extract_reactions(message): # pylint: disable=too-many-branches
    reactions = []

    if six.PY2:
        return reactions

    import emoji # pylint: disable=import-outside-toplevel

    cleaned_text = emoji.replace_emoji(message, replace='|EMOJI|')

    print('[1] reactions: %s' % json.dumps(reactions))

    for pattern in ADD_EMOJI_REACT_PATTERNS:
        if re.match(pattern, cleaned_text):
            print('[1.5] match pattern: %s (%s)' % (pattern, cleaned_text))

            for token in emoji.analyze(message):
                if (token.value.emoji in reactions) is False:
                    reactions.append(token.value.emoji)

    print('[2] reactions: %s' % json.dumps(reactions))

    if len(reactions) == 0:
        for pattern in REMOVE_EMOJI_REACT_PATTERNS:
            if re.match(pattern, cleaned_text):
                print('[2.5] match pattern: %s (%s)' % (pattern, cleaned_text))
                
                for token in emoji.analyze(message):
                    if (token.value.emoji in reactions) is False:
                        reactions.append('-%s' % token.value.emoji)

    print('[3] reactions: %s' % json.dumps(reactions))

    if len(reactions) == 0:
        if re.match('^Reacted with a sticker to “.*”$', cleaned_text):
            reactions.append('iOS sticker')

    if len(reactions) == 0:
        if re.match('^Liked “.*”$', cleaned_text):
            reactions.append('like')

        if re.match('^Disliked “.*”$', cleaned_text):
            reactions.append('dislike')

        if re.match('^Emphasized “.*”$', cleaned_text):
            reactions.append('emphasis')

        if re.match('^Loved “.*”$', cleaned_text):
            reactions.append('love')

    print('[4] reactions: %s' % json.dumps(reactions))

    if len(reactions) == 0:
        if re.match('^Removed a .* from “', cleaned_text):
            reaction_tokens = cleaned_text.replace('Removed a ', '').split(' from ')

            reactions.append(reaction_tokens[0].strip())

    print('[5] reactions: %s' % json.dumps(reactions))

    return reactions
