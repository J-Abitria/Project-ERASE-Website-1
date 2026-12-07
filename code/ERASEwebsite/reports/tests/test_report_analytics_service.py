from datetime import date, datetime, timedelta
from decimal import Decimal
from django.test import TestCase
from reports.models import FundingEntry, WorkshopAttendance, StudentSupport, SocialMediaMetric
from reports.services import (
    REPORT_PERIOD_CHOICES,
    ReportsAnalyticsService,
    resolve_social_period,
)


class ReportAnalyticsServiceTests(TestCase):
    """Unit tests for metric aggregations and query operations in ReportsAnalyticsService."""

    def test_fundraising_data_empty(self):
        """Fundraising calculations when no entries exist."""
        data = ReportsAnalyticsService.get_fundraising_data()
        self.assertEqual(data['funding_total'], 0)
        self.assertEqual(data['donations_total'], 0)
        self.assertEqual(data['grants_total'], 0)
        self.assertEqual(data['funding_years'], [])
        self.assertEqual(data['funding_entries'].count(), 0)

    def test_fundraising_data_totals_and_filters(self):
        """Fundraising calculations with entries, year filter, and fund_type filter."""
        FundingEntry.objects.create(
            date=date(2025, 6, 1),
            source="Donor A",
            fund_type="donation",
            amount=Decimal("1000.00"),
        )
        FundingEntry.objects.create(
            date=date(2026, 2, 1),
            source="Grant B",
            fund_type="grant",
            amount=Decimal("5000.00"),
        )
        FundingEntry.objects.create(
            date=date(2026, 4, 1),
            source="Donor C",
            fund_type="donation",
            amount=Decimal("500.00"),
        )

        # Unfiltered
        data = ReportsAnalyticsService.get_fundraising_data()
        self.assertEqual(data['funding_total'], Decimal("6500.00"))
        self.assertEqual(data['donations_total'], Decimal("1500.00"))
        self.assertEqual(data['grants_total'], Decimal("5000.00"))
        self.assertEqual(data['funding_years'], [2026, 2025])
        self.assertEqual(data['funding_entries'].count(), 3)

        # Filter by year 2026
        data_2026 = ReportsAnalyticsService.get_fundraising_data(year_filter='2026')
        self.assertEqual(data_2026['funding_total'], Decimal("5500.00"))
        self.assertEqual(data_2026['donations_total'], Decimal("500.00"))
        self.assertEqual(data_2026['grants_total'], Decimal("5000.00"))
        self.assertEqual(data_2026['funding_entries'].count(), 2)

        # Filter by fund_type 'donation'
        data_donations = ReportsAnalyticsService.get_fundraising_data(type_filter='donation')
        self.assertEqual(data_donations['funding_total'], Decimal("1500.00"))
        self.assertEqual(data_donations['donations_total'], Decimal("1500.00"))
        self.assertEqual(data_donations['grants_total'], 0)
        self.assertEqual(data_donations['funding_entries'].count(), 2)

    def test_fundraising_data_filters_and_totals_by_date_range(self):
        FundingEntry.objects.create(
            date=date(2026, 1, 5), source='Included', fund_type='donation', amount='100.00',
        )
        FundingEntry.objects.create(
            date=date(2026, 2, 5), source='Excluded', fund_type='grant', amount='300.00',
        )

        data = ReportsAnalyticsService.get_fundraising_data(
            period='custom',
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 31),
        )

        self.assertEqual(data['funding_entries'].count(), 1)
        self.assertEqual(data['funding_total'], Decimal('100.00'))
        self.assertEqual(data['donations_total'], Decimal('100.00'))
        self.assertEqual(data['grants_total'], 0)

    def test_workshops_data_empty(self):
        """Workshop metrics with no workshop attendance records."""
        data = ReportsAnalyticsService.get_workshops_data()
        self.assertEqual(data['workshop_count'], 0)
        self.assertEqual(data['total_attendees'], 0)
        self.assertEqual(data['avg_attendees'], 0)

    def test_workshops_data_aggregations(self):
        """Workshop metrics with multiple records."""
        WorkshopAttendance.objects.create(
            workshop_name="Workshop 1",
            date=date(2026, 3, 1),
            attendee_count=20,
        )
        WorkshopAttendance.objects.create(
            workshop_name="Workshop 2",
            date=date(2026, 3, 15),
            attendee_count=35,
        )
        data = ReportsAnalyticsService.get_workshops_data()
        self.assertEqual(data['workshop_count'], 2)
        self.assertEqual(data['total_attendees'], 55)
        self.assertEqual(data['avg_attendees'], 27.5)

    def test_workshops_data_filters_summaries_by_date_range(self):
        WorkshopAttendance.objects.create(
            workshop_name='Included', date=date(2026, 1, 10), attendee_count=20,
        )
        WorkshopAttendance.objects.create(
            workshop_name='Excluded', date=date(2026, 2, 10), attendee_count=40,
        )

        data = ReportsAnalyticsService.get_workshops_data(
            period='custom',
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 31),
        )

        self.assertEqual(data['workshop_count'], 1)
        self.assertEqual(data['total_attendees'], 20)
        self.assertEqual(data['avg_attendees'], 20)

    def test_student_support_data_aggregations(self):
        """Student support totals for current year and all time."""
        current_year = datetime.now().year
        StudentSupport.objects.create(year=current_year - 1, student_count=100)
        StudentSupport.objects.create(year=current_year, student_count=150)
        StudentSupport.objects.create(year=current_year, student_count=50)

        data = ReportsAnalyticsService.get_student_support_data()
        self.assertEqual(data['current_year'], current_year)
        self.assertEqual(data['current_year_students'], 200)
        self.assertEqual(data['all_time_students'], 300)

    def test_student_support_data_filters_years_covered_by_date_range(self):
        StudentSupport.objects.create(year=2024, student_count=100)
        StudentSupport.objects.create(year=2025, student_count=150)
        StudentSupport.objects.create(year=2026, student_count=200)

        data = ReportsAnalyticsService.get_student_support_data(
            period='custom',
            start_date=date(2025, 6, 1),
            end_date=date(2026, 2, 1),
        )

        self.assertQuerySetEqual(
            data['student_entries'].values_list('year', flat=True),
            [2026, 2025],
        )
        self.assertEqual(data['all_time_students'], 350)

    def test_social_media_data_and_filter(self):
        """Social media metrics query and platform filtering."""
        SocialMediaMetric.objects.create(platform='instagram', date=date(2026, 1, 1), followers=500)
        SocialMediaMetric.objects.create(platform='facebook', date=date(2026, 1, 1), followers=800)

        # Unfiltered
        data = ReportsAnalyticsService.get_social_media_data()
        self.assertEqual(data['social_entries'].count(), 2)

        # Filtered
        data_insta = ReportsAnalyticsService.get_social_media_data(platform_filter='instagram')
        self.assertEqual(data_insta['social_entries'].count(), 1)
        self.assertEqual(data_insta['social_entries'].first().platform, 'instagram')

    def test_social_media_averages_skip_blanks_but_keep_zeroes(self):
        """Averages ignore NULL metrics while explicit zeroes still count."""
        SocialMediaMetric.objects.create(
            platform='instagram', date=date(2026, 1, 1), likes=10, comments=None, shares=0, post_reach=100,
        )
        SocialMediaMetric.objects.create(
            platform='instagram', date=date(2026, 1, 2), likes=20, comments=4, shares=None, post_reach=None,
        )

        data = ReportsAnalyticsService.get_social_media_data()
        self.assertEqual(data['social_avg_likes'], 15)
        self.assertEqual(data['social_avg_comments'], 4)
        self.assertEqual(data['social_avg_shares'], 0)
        self.assertEqual(data['social_avg_post_reach'], 100)

    def test_social_media_averages_none_when_no_metrics(self):
        """Averages are None when no record has a value for the metric."""
        SocialMediaMetric.objects.create(platform='facebook', date=date(2026, 1, 1))

        data = ReportsAnalyticsService.get_social_media_data()
        self.assertIsNone(data['social_avg_likes'])
        self.assertIsNone(data['social_avg_post_reach'])

    def test_social_media_custom_date_range_filters_records_and_averages(self):
        """Custom start/end dates limit both the record list and the averages."""
        SocialMediaMetric.objects.create(platform='instagram', date=date(2025, 12, 31), likes=1000)
        SocialMediaMetric.objects.create(platform='instagram', date=date(2026, 1, 5), likes=10)
        SocialMediaMetric.objects.create(platform='instagram', date=date(2026, 1, 10), likes=20)
        SocialMediaMetric.objects.create(platform='instagram', date=date(2026, 2, 1), likes=1000)

        _, start, end = resolve_social_period('custom', '2026-01-01', '2026-01-31')
        data = ReportsAnalyticsService.get_social_media_data(
            period='custom', start_date=start, end_date=end,
        )
        self.assertEqual(data['social_entries'].count(), 2)
        self.assertEqual(data['social_avg_likes'], 15)
        self.assertEqual(data['social_start_date'], date(2026, 1, 1))

    def test_resolve_social_period_presets(self):
        """Preset periods resolve to inclusive windows ending today."""
        today = date.today()
        self.assertEqual(resolve_social_period('all'), ('all', None, None))
        self.assertEqual(resolve_social_period('7d'), ('7d', today - timedelta(days=6), today))
        self.assertEqual(resolve_social_period('30d'), ('30d', today - timedelta(days=29), today))
        self.assertEqual(resolve_social_period('90d'), ('90d', today - timedelta(days=89), today))
        self.assertEqual(resolve_social_period('ytd'), ('ytd', date(today.year, 1, 1), today))

    def test_resolve_social_period_invalid_input_falls_back(self):
        """Unknown periods and invalid explicit dates fall back to all time."""
        self.assertEqual(resolve_social_period('bogus'), ('all', None, None))
        self.assertEqual(resolve_social_period('custom', 'not-a-date', ''), ('all', None, None))

    def test_report_period_choices_do_not_include_custom_option(self):
        self.assertNotIn('custom', [value for value, _label in REPORT_PERIOD_CHOICES])
        self.assertEqual(
            resolve_social_period('all', '2026-01-01', '2026-01-31'),
            ('custom', date(2026, 1, 1), date(2026, 1, 31)),
        )

