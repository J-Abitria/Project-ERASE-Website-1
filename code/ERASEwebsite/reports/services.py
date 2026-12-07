from datetime import date, datetime, timedelta
from django.db.models import Avg, Sum
from .models import FundingEntry, WorkshopAttendance, StudentSupport, SocialMediaMetric


REPORT_PERIOD_CHOICES = (
    ('all', 'All time'),
    ('7d', 'Last 7 days'),
    ('30d', 'Last 30 days'),
    ('90d', 'Last 90 days'),
    ('ytd', 'Year to date'),
)

# Keep the original name available for existing report integrations.
SOCIAL_PERIOD_CHOICES = REPORT_PERIOD_CHOICES


def resolve_report_period(period='all', start_value='', end_value=''):
    """Return a period and inclusive date bounds, with explicit dates taking precedence."""
    start_date = _parse_iso_date(start_value)
    end_date = _parse_iso_date(end_value)
    if start_date or end_date:
        preset_bounds = _preset_period_bounds(period)
        if preset_bounds == (start_date, end_date):
            return period, start_date, end_date
        return 'custom', start_date, end_date

    valid_periods = {key for key, _label in REPORT_PERIOD_CHOICES}
    if period not in valid_periods:
        period = 'all'

    today = date.today()
    preset_bounds = _preset_period_bounds(period, today)
    if preset_bounds != (None, None):
        return period, *preset_bounds
    return period, None, None


def resolve_social_period(period='all', start_value='', end_value=''):
    return resolve_report_period(period, start_value, end_value)


def _parse_iso_date(value):
    try:
        return date.fromisoformat(value) if value else None
    except (TypeError, ValueError):
        return None


def _preset_period_bounds(period, today=None):
    today = today or date.today()
    if period == '7d':
        return today - timedelta(days=6), today
    if period == '30d':
        return today - timedelta(days=29), today
    if period == '90d':
        return today - timedelta(days=89), today
    if period == 'ytd':
        return date(today.year, 1, 1), today
    return None, None


class ReportsAnalyticsService:
    """Service class encapsulating metric aggregations and query operations for reports."""

    @staticmethod
    def get_fundraising_data(
        year_filter='', type_filter='', period='all', start_date=None, end_date=None,
    ):
        funding_entries = FundingEntry.objects.all()
        if year_filter:
            funding_entries = funding_entries.filter(date__year=year_filter)
        if type_filter:
            funding_entries = funding_entries.filter(fund_type=type_filter)
        funding_entries = _filter_date_range(funding_entries, start_date, end_date)

        funding_total = funding_entries.aggregate(total=Sum('amount'))['total'] or 0
        donations_total = funding_entries.filter(fund_type='donation').aggregate(total=Sum('amount'))['total'] or 0
        grants_total = funding_entries.filter(fund_type='grant').aggregate(total=Sum('amount'))['total'] or 0

        funding_years = sorted(
            set(FundingEntry.objects.values_list('date__year', flat=True)),
            reverse=True
        )

        return {
            'funding_entries': funding_entries,
            'year_filter': year_filter,
            'type_filter': type_filter,
            'funding_years': funding_years,
            'funding_total': funding_total,
            'donations_total': donations_total,
            'grants_total': grants_total,
            'fundraising_period': period,
            'fundraising_period_choices': REPORT_PERIOD_CHOICES,
            'fundraising_start_date': start_date,
            'fundraising_end_date': end_date,
        }

    @staticmethod
    def get_workshops_data(period='all', start_date=None, end_date=None):
        workshops = WorkshopAttendance.objects.all()
        workshops = _filter_date_range(workshops, start_date, end_date)
        workshop_count = workshops.count()
        total_attendees = workshops.aggregate(total=Sum('attendee_count'))['total'] or 0
        avg_attendees = round(total_attendees / workshop_count, 1) if workshop_count else 0

        return {
            'workshops': workshops,
            'workshop_count': workshop_count,
            'total_attendees': total_attendees,
            'avg_attendees': avg_attendees,
            'workshops_period': period,
            'workshops_period_choices': REPORT_PERIOD_CHOICES,
            'workshops_start_date': start_date,
            'workshops_end_date': end_date,
        }

    @staticmethod
    def get_student_support_data(period='all', start_date=None, end_date=None):
        student_entries = StudentSupport.objects.all()
        if start_date:
            student_entries = student_entries.filter(year__gte=start_date.year)
        if end_date:
            student_entries = student_entries.filter(year__lte=end_date.year)
        current_year = datetime.now().year
        current_year_students = (
            student_entries.filter(year=current_year)
            .aggregate(total=Sum('student_count'))['total'] or 0
        )
        all_time_students = student_entries.aggregate(total=Sum('student_count'))['total'] or 0

        return {
            'student_entries': student_entries,
            'current_year': current_year,
            'current_year_students': current_year_students,
            'all_time_students': all_time_students,
            'students_period': period,
            'students_period_choices': REPORT_PERIOD_CHOICES,
            'students_start_date': start_date,
            'students_end_date': end_date,
            'students_period_filtered': bool(start_date or end_date),
        }

    @staticmethod
    def get_social_media_data(platform_filter='', period='all', start_date=None, end_date=None):
        social_entries = SocialMediaMetric.objects.all()
        if platform_filter:
            social_entries = social_entries.filter(platform=platform_filter)
        if start_date:
            social_entries = social_entries.filter(date__gte=start_date)
        if end_date:
            social_entries = social_entries.filter(date__lte=end_date)

        # Avg ignores NULL values, so blank metrics are excluded while explicit zeros still count.
        averages = social_entries.aggregate(
            avg_likes=Avg('likes'),
            avg_comments=Avg('comments'),
            avg_shares=Avg('shares'),
            avg_post_reach=Avg('post_reach'),
        )

        return {
            'social_entries': social_entries,
            'platform_filter': platform_filter,
            'platform_choices': SocialMediaMetric.PLATFORM_CHOICES,
            'social_period': period,
            'social_period_choices': SOCIAL_PERIOD_CHOICES,
            'social_start_date': start_date,
            'social_end_date': end_date,
            'social_avg_likes': _round_average(averages['avg_likes']),
            'social_avg_comments': _round_average(averages['avg_comments']),
            'social_avg_shares': _round_average(averages['avg_shares']),
            'social_avg_post_reach': _round_average(averages['avg_post_reach']),
        }


def _round_average(value):
    return round(value, 1) if value is not None else None


def _filter_date_range(queryset, start_date, end_date):
    if start_date:
        queryset = queryset.filter(date__gte=start_date)
    if end_date:
        queryset = queryset.filter(date__lte=end_date)
    return queryset

