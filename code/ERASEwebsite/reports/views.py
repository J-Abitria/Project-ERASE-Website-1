from io import BytesIO
import hmac

from django.conf import settings
from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.views import View
from django.views.decorators.http import require_GET
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.utils.translation import gettext as _, gettext_lazy as _lazy
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Spacer, Table, TableStyle, Paragraph

from .models import FundingEntry, WorkshopAttendance, StudentSupport, SocialMediaMetric
from .forms import FundingEntryForm, WorkshopAttendanceForm, StudentSupportForm, SocialMediaMetricForm
from .services import (
    ReportsAnalyticsService,
    REPORT_PERIOD_CHOICES,
    resolve_report_period,
)
from event_calendar.services import sync_completed_events


def _report_period_params(querydict):
    """Read period filters from GET params and resolve their date bounds."""
    return resolve_report_period(
        querydict.get('period', 'all'),
        querydict.get('start_date', ''),
        querydict.get('end_date', ''),
    )


def _report_period_label(period, start_date, end_date):
    labels = dict(REPORT_PERIOD_CHOICES)
    label = str(labels.get(period, labels['all']))
    if period == 'custom':
        start = start_date.isoformat() if start_date else _('Start')
        end = end_date.isoformat() if end_date else _('End')
        return '{} ({} – {})'.format(_('Custom range'), start, end)
    if start_date and end_date:
        return '{} ({} – {})'.format(label, start_date.isoformat(), end_date.isoformat())
    return label


@require_GET
def sync_completed_events_cron(request):
    cron_secret = settings.CRON_SECRET
    if not cron_secret:
        return JsonResponse({'error': 'Cron authentication is not configured.'}, status=503)

    authorization = request.headers.get('Authorization', '')
    if not hmac.compare_digest(authorization, f'Bearer {cron_secret}'):
        return JsonResponse({'error': 'Unauthorized.'}, status=401)

    created_count = sync_completed_events()
    return JsonResponse({'created': created_count})


class StaffRequiredMixin(UserPassesTestMixin):
    """Mixin ensuring the user is staff or superuser."""
    def test_func(self):
        return self.request.user.is_staff or self.request.user.is_superuser

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return redirect('pages:login')
        raise PermissionDenied


class ReportsDashboardView(LoginRequiredMixin, StaffRequiredMixin, View):
    """Class-Based View for viewing and managing reporting dashboard tabs."""
    template_name = 'reports.html'
    valid_tabs = {'fundraising', 'workshops', 'students', 'social'}

    def get(self, request, *args, **kwargs):
        active_tab = request.GET.get('tab', 'fundraising')
        if active_tab not in self.valid_tabs:
            active_tab = 'fundraising'
        year_filter = request.GET.get('year', '')
        type_filter = request.GET.get('fund_type', '')
        platform_filter = request.GET.get('platform', '')
        period, start_date, end_date = _report_period_params(request.GET)

        context = {
            'funding_form': FundingEntryForm(),
            'workshop_form': WorkshopAttendanceForm(),
            'workshop_edit_form': WorkshopAttendanceForm(auto_id='edit_%s'),
            'editing_workshop_id': '',
            'student_form': StudentSupportForm(),
            'social_form': SocialMediaMetricForm(),
            'active_tab': active_tab,
        }

        context.update(ReportsAnalyticsService.get_fundraising_data(
            year_filter, type_filter, period, start_date, end_date,
        ))
        context.update(ReportsAnalyticsService.get_workshops_data(
            period, start_date, end_date,
        ))
        context.update(ReportsAnalyticsService.get_student_support_data(
            period, start_date, end_date,
        ))
        context.update(ReportsAnalyticsService.get_social_media_data(
            platform_filter, period, start_date, end_date,
        ))

        return render(request, self.template_name, context)

    def post(self, request, *args, **kwargs):
        form_type = request.POST.get('form_type')
        handlers = {
            'funding': self._handle_funding,
            'workshop': self._handle_workshop,
            'edit_workshop': self._handle_workshop_edit,
            'student': self._handle_student,
            'social': self._handle_social,
        }

        handler = handlers.get(form_type)
        if handler:
            return handler(request)

        return redirect('pages:reports')

    def _handle_funding(self, request):
        form = FundingEntryForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, _('Funding entry added.'))
            return redirect(reverse('pages:reports') + '?tab=fundraising')
        return self._render_with_form_error(request, 'fundraising', funding_form=form)

    def _handle_workshop(self, request):
        form = WorkshopAttendanceForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, _('Workshop record added.'))
            return redirect(reverse('pages:reports') + '?tab=workshops')
        return self._render_with_form_error(request, 'workshops', workshop_form=form)

    def _handle_workshop_edit(self, request):
        workshop = get_object_or_404(
            WorkshopAttendance,
            pk=request.POST.get('workshop_id'),
        )
        form = WorkshopAttendanceForm(
            request.POST,
            instance=workshop,
            auto_id='edit_%s',
        )
        if form.is_valid():
            form.save()
            messages.success(request, _('Workshop record updated.'))
            return redirect(reverse('pages:reports') + '?tab=workshops')
        return self._render_with_form_error(
            request,
            'workshops',
            workshop_edit_form=form,
            editing_workshop_id=workshop.pk,
        )

    def _handle_student(self, request):
        form = StudentSupportForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, _('Student support entry added.'))
            return redirect(reverse('pages:reports') + '?tab=students')
        return self._render_with_form_error(request, 'students', student_form=form)

    def _handle_social(self, request):
        form = SocialMediaMetricForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, _('Social media entry added.'))
            return redirect(reverse('pages:reports') + '?tab=social')
        return self._render_with_form_error(request, 'social', social_form=form)

    def _render_with_form_error(self, request, tab_name, **form_overrides):
        context = {
            'funding_form': form_overrides.get('funding_form', FundingEntryForm()),
            'workshop_form': form_overrides.get('workshop_form', WorkshopAttendanceForm()),
            'workshop_edit_form': form_overrides.get(
                'workshop_edit_form',
                WorkshopAttendanceForm(auto_id='edit_%s'),
            ),
            'editing_workshop_id': form_overrides.get('editing_workshop_id', ''),
            'student_form': form_overrides.get('student_form', StudentSupportForm()),
            'social_form': form_overrides.get('social_form', SocialMediaMetricForm()),
            'active_tab': tab_name,
        }
        period, start_date, end_date = _report_period_params(request.GET)
        context.update(ReportsAnalyticsService.get_fundraising_data(
            period=period, start_date=start_date, end_date=end_date,
        ))
        context.update(ReportsAnalyticsService.get_workshops_data(
            period, start_date, end_date,
        ))
        context.update(ReportsAnalyticsService.get_student_support_data(
            period, start_date, end_date,
        ))
        context.update(ReportsAnalyticsService.get_social_media_data(
            request.GET.get('platform', ''), period, start_date, end_date,
        ))
        return render(request, self.template_name, context)


class ReportsPdfView(LoginRequiredMixin, StaffRequiredMixin, View):
    """Generate a PDF for one report type and its active filters."""

    def get(self, request, *args, **kwargs):
        report_type = request.GET.get('report', 'fundraising')
        report_titles = {
            'fundraising': _('Fundraising'),
            'workshops': _('Workshop Attendance'),
            'students': _('Students Supported'),
            'social': _('Social Media Metrics'),
        }
        if report_type not in report_titles:
            return HttpResponseBadRequest(_('Unknown report type.'))

        year_filter = request.GET.get('year', '')
        type_filter = request.GET.get('fund_type', '')
        platform_filter = request.GET.get('platform', '')
        period, start_date, end_date = _report_period_params(request.GET)

        buffer = BytesIO()
        document = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=0.45 * inch,
            leftMargin=0.45 * inch,
            topMargin=0.45 * inch,
            bottomMargin=0.45 * inch,
        )
        styles = getSampleStyleSheet()
        story = [
            Paragraph('Project ERASE — {}'.format(report_titles[report_type]), styles['Title']),
            Spacer(1, 0.2 * inch),
        ]

        if report_type == 'fundraising':
            fundraising = ReportsAnalyticsService.get_fundraising_data(
                year_filter, type_filter, period, start_date, end_date,
            )
            story.extend([
                Paragraph(
                    _('Period: {}').format(_report_period_label(
                        fundraising['fundraising_period'],
                        fundraising['fundraising_start_date'],
                        fundraising['fundraising_end_date'],
                    )),
                    styles['Normal'],
                ),
                Paragraph(
                    _('Filters: year={}; funding type={}').format(
                        year_filter or _('All'), type_filter or _('All')
                    ),
                    styles['Normal'],
                ),
                Paragraph(
                    _('Total raised: ${} | Donations: ${} | Grants: ${}').format(
                        fundraising['funding_total'],
                        fundraising['donations_total'],
                        fundraising['grants_total'],
                    ),
                    styles['Normal'],
                ),
                self._table(
                    [_('Date'), _('Source'), _('Type'), _('Amount'), _('Notes')],
                    [
                        [entry.date, entry.source, entry.get_fund_type_display(), '${}'.format(entry.amount), entry.notes or '-']
                        for entry in fundraising['funding_entries']
                    ],
                ),
            ])
        elif report_type == 'workshops':
            workshops = ReportsAnalyticsService.get_workshops_data(
                period, start_date, end_date,
            )
            story.extend([
                Paragraph(
                    _('Period: {}').format(_report_period_label(
                        workshops['workshops_period'],
                        workshops['workshops_start_date'],
                        workshops['workshops_end_date'],
                    )),
                    styles['Normal'],
                ),
                Paragraph(
                    _('Workshops: {} | Attendees: {} | Average attendees: {}').format(
                        workshops['workshop_count'], workshops['total_attendees'], workshops['avg_attendees']
                    ),
                    styles['Normal'],
                ),
                self._table(
                    [_('Workshop'), _('Date'), _('Location'), _('Attendees'), _('Sign Ups'), _('Notes')],
                    [
                        [
                            entry.workshop_name,
                            entry.date,
                            entry.location or '-',
                            entry.attendee_count,
                            entry.sign_ups,
                            entry.notes or '-',
                        ]
                        for entry in workshops['workshops']
                    ],
                ),
            ])
        elif report_type == 'students':
            students = ReportsAnalyticsService.get_student_support_data(
                period, start_date, end_date,
            )
            student_total_label = (
                _('Selected period total')
                if students['students_period_filtered']
                else _('All-time total')
            )
            story.extend([
                Paragraph(
                    _('Period: {}').format(_report_period_label(
                        students['students_period'],
                        students['students_start_date'],
                        students['students_end_date'],
                    )),
                    styles['Normal'],
                ),
                Paragraph(
                    _('Current year: {} | {}: {}').format(
                        students['current_year_students'],
                        student_total_label,
                        students['all_time_students'],
                    ),
                    styles['Normal'],
                ),
                self._table(
                    [_('Year'), _('Students Supported'), _('Notes')],
                    [
                        [entry.year, entry.student_count, entry.notes or '-']
                        for entry in students['student_entries']
                    ],
                ),
            ])
        else:
            social = ReportsAnalyticsService.get_social_media_data(
                platform_filter, period, start_date, end_date,
            )
            story.extend([
                Paragraph(_('Platform: {}').format(platform_filter or _('All')), styles['Normal']),
                Paragraph(_('Period: {}').format(_report_period_label(
                    social['social_period'], social['social_start_date'], social['social_end_date'],
                )), styles['Normal']),
                self._table(
                    [_('Platform'), _('Date'), _('Followers'), _('Reach'), _('Likes'), _('Shares'), _('Comments'), _('Notes')],
                    [
                        [
                            entry.get_platform_display(),
                            entry.date,
                            '-' if entry.followers is None else entry.followers,
                            '-' if entry.post_reach is None else entry.post_reach,
                            '-' if entry.likes is None else entry.likes,
                            '-' if entry.shares is None else entry.shares,
                            '-' if entry.comments is None else entry.comments,
                            entry.notes or '-',
                        ]
                        for entry in social['social_entries']
                    ],
                ),
            ])
        document.build(story)
        response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
        response['Content-Disposition'] = 'attachment; filename="erase-{}-report.pdf"'.format(report_type)
        return response

    @staticmethod
    def _table(headers, rows):
        table = Table([headers] + rows, repeatRows=1, hAlign='LEFT')
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f4e5f')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('GRID', (0, 0), (-1, -1), 0.35, colors.HexColor('#b8c4c8')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('FONTSIZE', (0, 0), (-1, -1), 7),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#eef3f4')]),
        ]))
        return table


class BaseReportDeleteView(LoginRequiredMixin, StaffRequiredMixin, View):
    """Abstract base class for deleting report records."""
    model = None
    tab_name = 'fundraising'
    success_message = _lazy('Entry deleted.')

    def post(self, request, pk, *args, **kwargs):
        entry = get_object_or_404(self.model, pk=pk)
        entry.delete()
        messages.success(request, self.success_message)
        return redirect(reverse('pages:reports') + f'?tab={self.tab_name}')


class DeleteFundingView(BaseReportDeleteView):
    model = FundingEntry
    tab_name = 'fundraising'
    success_message = _lazy('Funding entry deleted.')


class DeleteWorkshopAttendanceView(BaseReportDeleteView):
    model = WorkshopAttendance
    tab_name = 'workshops'
    success_message = _lazy('Workshop record deleted.')


class DeleteStudentSupportView(BaseReportDeleteView):
    model = StudentSupport
    tab_name = 'students'
    success_message = _lazy('Student support entry deleted.')


class DeleteSocialMediaView(BaseReportDeleteView):
    model = SocialMediaMetric
    tab_name = 'social'
    success_message = _lazy('Social media entry deleted.')
