from datetime import date

from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.urls import reverse
from reports.models import FundingEntry, WorkshopAttendance, StudentSupport, SocialMediaMetric


class ReportsDashboardViewTests(TestCase):
    """Unit tests for ReportsDashboardView (access control, tab rendering, and form submissions)."""

    def setUp(self):
        self.client = Client()
        self.url = reverse('pages:reports')

        self.normal_user = User.objects.create_user(username="normal", password="Password123!")
        self.staff_user = User.objects.create_user(username="staff", password="Password123!", is_staff=True)
        self.superuser = User.objects.create_superuser(username="super", password="Password123!")

    def test_reports_dashboard_access_control(self):
        """Anonymous user redirects to login; normal user receives 403; staff/superuser get 200."""
        # Anonymous
        anon_res = self.client.get(self.url)
        self.assertRedirects(anon_res, reverse('pages:login'))

        # Normal User
        self.client.login(username="normal", password="Password123!")
        user_res = self.client.get(self.url)
        self.assertEqual(user_res.status_code, 403)
        self.client.logout()

        # Staff User
        self.client.login(username="staff", password="Password123!")
        staff_res = self.client.get(self.url)
        self.assertEqual(staff_res.status_code, 200)
        self.assertTemplateUsed(staff_res, 'reports.html')

    def test_reports_dashboard_get_tabs_and_filters(self):
        """GET with custom active tab and filters populates context."""
        self.client.login(username="staff", password="Password123!")
        response = self.client.get(self.url, {
            'tab': 'workshops',
            'year': '2026',
            'fund_type': 'grant',
            'platform': 'instagram',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['active_tab'], 'workshops')
        self.assertEqual(response.context['year_filter'], '2026')
        self.assertEqual(response.context['type_filter'], 'grant')
        self.assertEqual(response.context['platform_filter'], 'instagram')

    def test_post_funding_valid_and_invalid(self):
        """POST form_type='funding' creates entry on valid input, or re-renders with errors."""
        self.client.login(username="staff", password="Password123!")

        # Valid POST
        valid_res = self.client.post(self.url, {
            'form_type': 'funding',
            'date': '2026-06-01',
            'source': 'Global Giving',
            'fund_type': 'grant',
            'amount': '3000.00',
            'notes': 'Summer grant',
        })
        self.assertRedirects(valid_res, self.url + '?tab=fundraising')
        self.assertTrue(FundingEntry.objects.filter(source='Global Giving').exists())

        # Invalid POST
        invalid_res = self.client.post(self.url, {
            'form_type': 'funding',
            'date': '',
            'source': '',
            'amount': 'not-a-number',
        })
        self.assertEqual(invalid_res.status_code, 200)
        self.assertTrue(invalid_res.context['funding_form'].errors)

    def test_post_workshop_valid_and_invalid(self):
        """POST form_type='workshop' creates record on valid input, or re-renders with errors."""
        self.client.login(username="staff", password="Password123!")

        # Valid POST
        valid_res = self.client.post(self.url, {
            'form_type': 'workshop',
            'workshop_name': 'AI in STEM',
            'date': '2026-07-15',
            'location': 'Auditorium',
            'attendee_count': 50,
            'notes': 'High engagement',
        })
        self.assertRedirects(valid_res, self.url + '?tab=workshops')
        self.assertTrue(WorkshopAttendance.objects.filter(workshop_name='AI in STEM').exists())

        # Invalid POST
        invalid_res = self.client.post(self.url, {
            'form_type': 'workshop',
            'workshop_name': '',
            'date': '',
        })
        self.assertEqual(invalid_res.status_code, 200)
        self.assertTrue(invalid_res.context['workshop_form'].errors)

    def test_staff_can_edit_workshop_record(self):
        self.client.force_login(self.staff_user)
        workshop = WorkshopAttendance.objects.create(
            workshop_name='Original workshop',
            date='2026-07-15',
            location='Old location',
            attendee_count=20,
            sign_ups=12,
            notes='Original notes',
        )

        page = self.client.get(self.url, {'tab': 'workshops'})
        self.assertContains(page, 'workshop-edit-trigger')
        self.assertContains(page, 'data-workshop-name="Original workshop"')
        self.assertContains(page, '<td>12</td>', html=True)
        self.assertContains(page, 'id="workshop-edit-dialog"')
        self.assertContains(page, 'id="edit_workshop_name"')
        self.assertContains(page, 'reports.js?v=2')

        response = self.client.post(self.url, {
            'form_type': 'edit_workshop',
            'workshop_id': workshop.pk,
            'workshop_name': 'Updated workshop',
            'date': '2026-07-20',
            'location': 'New location',
            'attendee_count': 35,
            'notes': 'Updated notes',
        })

        self.assertRedirects(response, self.url + '?tab=workshops')
        workshop.refresh_from_db()
        self.assertEqual(workshop.workshop_name, 'Updated workshop')
        self.assertEqual(str(workshop.date), '2026-07-20')
        self.assertEqual(workshop.location, 'New location')
        self.assertEqual(workshop.attendee_count, 35)
        self.assertEqual(workshop.notes, 'Updated notes')

    def test_invalid_workshop_edit_reopens_modal_with_errors(self):
        self.client.force_login(self.staff_user)
        workshop = WorkshopAttendance.objects.create(
            workshop_name='Original workshop',
            date='2026-07-15',
            location='Old location',
            attendee_count=20,
            notes='Original notes',
        )

        response = self.client.post(self.url, {
            'form_type': 'edit_workshop',
            'workshop_id': workshop.pk,
            'workshop_name': '',
            'date': '2026-07-20',
            'location': 'New location',
            'attendee_count': 35,
            'notes': 'Updated notes',
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['active_tab'], 'workshops')
        self.assertEqual(response.context['editing_workshop_id'], workshop.pk)
        self.assertTrue(response.context['workshop_edit_form'].errors)
        self.assertContains(response, 'data-open-on-load="true"')
        self.assertContains(response, 'This field is required.')
        workshop.refresh_from_db()
        self.assertEqual(workshop.workshop_name, 'Original workshop')

    def test_regular_user_cannot_edit_workshop_record(self):
        self.client.force_login(self.normal_user)
        workshop = WorkshopAttendance.objects.create(
            workshop_name='Restricted workshop',
            date='2026-07-15',
        )

        response = self.client.post(self.url, {
            'form_type': 'edit_workshop',
            'workshop_id': workshop.pk,
            'workshop_name': 'Unauthorized change',
            'date': '2026-07-20',
            'location': '',
            'attendee_count': 35,
            'notes': '',
        })

        self.assertEqual(response.status_code, 403)
        workshop.refresh_from_db()
        self.assertEqual(workshop.workshop_name, 'Restricted workshop')

    def test_post_student_valid_and_invalid(self):
        """POST form_type='student' creates record on valid input, or re-renders with errors."""
        self.client.login(username="staff", password="Password123!")

        # Valid POST
        valid_res = self.client.post(self.url, {
            'form_type': 'student',
            'year': 2026,
            'student_count': 350,
            'notes': 'Annual cohort',
        })
        self.assertRedirects(valid_res, self.url + '?tab=students')
        self.assertTrue(StudentSupport.objects.filter(year=2026, student_count=350).exists())

        # Invalid POST
        invalid_res = self.client.post(self.url, {
            'form_type': 'student',
            'year': '',
            'student_count': '',
        })
        self.assertEqual(invalid_res.status_code, 200)
        self.assertTrue(invalid_res.context['student_form'].errors)

    def test_post_social_valid_and_invalid(self):
        """POST form_type='social' creates record on valid input, or re-renders with errors."""
        self.client.login(username="staff", password="Password123!")

        # Valid POST
        valid_res = self.client.post(self.url, {
            'form_type': 'social',
            'platform': 'instagram',
            'date': '2026-08-01',
            'followers': 2500,
            'post_reach': 6000,
            'likes': 250,
            'shares': 75,
            'comments': 75,
            'notes': 'Quarterly update',
        })
        self.assertRedirects(valid_res, self.url + '?tab=social')
        self.assertTrue(SocialMediaMetric.objects.filter(platform='instagram').exists())

        # Invalid POST
        invalid_res = self.client.post(self.url, {
            'form_type': 'social',
            'platform': 'unsupported',
            'date': '',
        })
        self.assertEqual(invalid_res.status_code, 200)
        self.assertTrue(invalid_res.context['social_form'].errors)

    def test_get_social_applies_custom_period_to_records_and_averages(self):
        """GET with period=custom filters social records and averages by the date range."""
        self.client.login(username="staff", password="Password123!")
        SocialMediaMetric.objects.create(platform='instagram', date=date(2026, 1, 5), likes=10, comments=2, shares=1, post_reach=100, followers=1)
        SocialMediaMetric.objects.create(platform='instagram', date=date(2026, 3, 5), likes=30, comments=4, shares=3, post_reach=300, followers=1)

        response = self.client.get(self.url, {
            'tab': 'social',
            'period': 'custom',
            'start_date': '2026-01-01',
            'end_date': '2026-01-31',
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['social_period'], 'custom')
        self.assertEqual(len(response.context['social_entries']), 1)
        self.assertEqual(response.context['social_avg_likes'], 10)
        self.assertEqual(response.context['social_avg_post_reach'], 100)
        self.assertNotContains(response, '<option value="custom">', html=False)

    def test_get_filters_each_report_tab_by_period(self):
        self.client.force_login(self.staff_user)
        FundingEntry.objects.create(
            date=date(2026, 1, 5), source='Included', amount='100.00',
        )
        FundingEntry.objects.create(
            date=date(2026, 2, 5), source='Excluded', amount='200.00',
        )
        WorkshopAttendance.objects.create(
            workshop_name='Included', date=date(2026, 1, 5),
        )
        WorkshopAttendance.objects.create(
            workshop_name='Excluded', date=date(2026, 2, 5),
        )
        StudentSupport.objects.create(year=2025, student_count=10)
        StudentSupport.objects.create(year=2026, student_count=20)

        response = self.client.get(self.url, {
            'tab': 'fundraising',
            'start_date': '2026-01-01',
            'end_date': '2026-01-31',
        })

        self.assertEqual(len(response.context['funding_entries']), 1)
        self.assertEqual(len(response.context['workshops']), 1)
        self.assertEqual(list(response.context['student_entries'].values_list('year', flat=True)), [2026])
        self.assertContains(response, 'name="start_date"')
        self.assertContains(response, 'name="end_date"')

    def test_get_social_invalid_period_falls_back_to_all(self):
        """An unrecognized period value falls back to 'all' instead of erroring."""
        self.client.login(username="staff", password="Password123!")
        response = self.client.get(self.url, {'tab': 'social', 'period': 'bogus'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['social_period'], 'all')

    def test_post_unknown_form_type(self):
        """POST with unrecognized form_type redirects to reports without modifying records."""
        self.client.login(username="staff", password="Password123!")
        response = self.client.post(self.url, {'form_type': 'unknown_type'})
        self.assertRedirects(response, self.url)
