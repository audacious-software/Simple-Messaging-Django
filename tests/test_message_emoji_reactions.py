# pylint: disable=line-too-long, no-member
# -*- coding: utf-8 -*-

import six

from django.test import TestCase

from ..utils import extract_reactions

class DetectEmojisTestCase(TestCase):
    def setUp(self):
        self.maxDiff = None # pylint: disable=invalid-name

    def test_detect_reactions(self):
        if six.PY2 is False:
            self.assertEqual(['🤘'], extract_reactions('Reacted 🤘 to “This message has horns.”'))
            self.assertEqual(['🌭'], extract_reactions('🌭 to “This message has a dog.”'))
            self.assertEqual(['-🌭'], extract_reactions('Removed 🌭 from “This message has no dog.”'))

            self.assertEqual(['iOS sticker'], extract_reactions('Reacted with a sticker to “This message has a sticker.”'))
            self.assertEqual(['like'], extract_reactions('Liked “Like me, please.”'))
            self.assertEqual(['dislike'], extract_reactions('Disliked “Don\'t like me, at all.”'))
            self.assertEqual(['emphasis'], extract_reactions('Emphasized “Emphasized, por favor.”'))
            self.assertEqual(['love'], extract_reactions('Loved “... is all there is.”'))
            self.assertEqual(['-👻'], extract_reactions('Removed a 👻 from “BOO!”'))
