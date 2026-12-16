import { CommonModule } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnInit, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ConcertService } from './concert.service';
import { Concert, ConcertComment, ConcertCommentInput, ReservationInput } from './concert.model';

@Component({
  selector: 'app-concert-details',
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './concert-details.component.html',
  styleUrl: './concert-details.component.css',
})
export class ConcertDetailsComponent implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly service = inject(ConcertService);

  concert: Concert | null = null;
  concerts: Concert[] = [];
  loading = true;
  error = '';
  bookingError = '';
  checkoutLoading = false;
  commentError = '';
  commentSuccess = '';
  comments: ConcertComment[] = [];
  commentsLoading = false;
  commentForm: ConcertCommentInput = { displayName: '', content: '' };
  form = this.emptyForm();

  get estimatedTotal(): number {
    const selectedConcert =
      this.concerts.find((item) => item.id === this.form.concertId) ?? this.concert;
    if (!selectedConcert) {
      return 0;
    }
    const multiplier = this.form.ticketType === 'VIP' ? 1.75 : 1;
    const unitPrice = Math.round(selectedConcert.price * multiplier * 100) / 100;
    return unitPrice * Number(this.form.quantity || 0);
  }

  ngOnInit(): void {
    const id = Number(this.route.snapshot.paramMap.get('id'));
    this.form.concertId = id;
    this.service.getConcerts().subscribe({
      next: (concerts) => (this.concerts = concerts),
      error: () => (this.bookingError = 'Could not load the concert list.'),
    });
    this.service.getConcert(id).subscribe({
      next: (concert) => {
        this.concert = concert;
        this.loading = false;
        this.loadComments(concert.id);
      },
      error: () => {
        this.error = 'This concert could not be found.';
        this.loading = false;
      },
    });
  }

  reserve(): void {
    this.bookingError = '';
    this.checkoutLoading = true;
    this.service.createStripeCheckout(this.form).subscribe({
      next: (checkout) => {
        window.location.assign(checkout.checkoutUrl);
      },
      error: (error: HttpErrorResponse) => {
        const messages = error.error?.errors;
        this.bookingError = Array.isArray(messages)
          ? messages.join(' ')
          : error.error?.error ??
            'Could not start payment. Please check your details and try again.';
        this.checkoutLoading = false;
      },
    });
  }

  addComment(): void {
    if (!this.concert) {
      return;
    }
    this.commentError = '';
    this.commentSuccess = '';
    this.service.createConcertComment(this.concert.id, this.commentForm).subscribe({
      next: (comment) => {
        this.comments = [comment, ...this.comments];
        this.commentForm = { displayName: '', content: '' };
        this.commentSuccess = 'Your comment was added.';
      },
      error: (error: HttpErrorResponse) => {
        const messages = error.error?.errors;
        this.commentError = Array.isArray(messages)
          ? messages.join(' ')
          : 'Could not add your comment. Please try again.';
      },
    });
  }

  private loadComments(concertId: number): void {
    this.commentsLoading = true;
    this.service.getConcertComments(concertId).subscribe({
      next: (comments) => {
        this.comments = comments;
        this.commentsLoading = false;
      },
      error: () => {
        this.commentError = 'Could not load comments for this concert.';
        this.commentsLoading = false;
      },
    });
  }

  private emptyForm(): ReservationInput {
    return {
      concertId: 0,
      firstName: '',
      lastName: '',
      email: '',
      phone: '',
      ticketType: 'General',
      quantity: 1,
      specialRequests: '',
    };
  }
}
