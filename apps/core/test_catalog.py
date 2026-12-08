"""The site shows only this group's objectives (1, 3, 4, 9, 10); the others stay in the catalogue but hidden."""
from django.test import TestCase
from django.urls import reverse

from apps.core.objectives_catalog import ACTIVE_OBJECTIVES, OBJECTIVES

OURS = [1, 3, 4, 9, 10]
OTHERS = [2, 5, 6, 7, 8]


class CatalogueTests(TestCase):
    def title(self, n):
        return next(o["title"] for o in OBJECTIVES if o["n"] == n)

    def test_catalogue_keeps_all_ten_entries_because_every_module_looks_itself_up(self):
        self.assertEqual([o["n"] for o in OBJECTIVES], list(range(1, 11)))
        for o in OBJECTIVES:
            self.assertIsInstance(o["active"], bool)

    def test_only_our_objectives_are_active_and_recommended(self):
        self.assertEqual([o["n"] for o in ACTIVE_OBJECTIVES], OURS)
        self.assertTrue(all(o["recommended"] for o in ACTIVE_OBJECTIVES))

    def test_objectives_page_lists_ours_and_hides_the_others(self):
        response = self.client.get(reverse("objectives_index"))
        self.assertEqual(response.status_code, 200)
        for n in OURS:
            self.assertContains(response, self.title(n))
        for n in OTHERS:
            self.assertNotContains(response, self.title(n))
        self.assertContains(response, "Nos outils")
        self.assertNotContains(response, "Objectif ")

    def test_home_page_recommends_only_active_objectives(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, self.title(10))
        self.assertNotContains(response, self.title(5))

    def test_hidden_objectives_are_still_reachable_by_url_not_deleted(self):
        for o in OBJECTIVES:
            if not o["active"]:
                response = self.client.get(f"/objectives/{o['slug']}/")
                self.assertIn(response.status_code, (200, 302), o["slug"])   # 302 = login redirect, never a 404
