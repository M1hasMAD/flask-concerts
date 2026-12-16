import { CommonModule } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnInit, inject } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ConcertService } from './concert.service';
import { Reservation } from './concert.model';

@Component({
  selector: 'app-payment-result',
  imports: [CommonModule, RouterLink],
  templateUrl: './payment-result.component.html',
  styleUrl: './payment-result.component.css',
})
export class PaymentResultComponent implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly service = inject(ConcertService);

  result: 'loading' | 'paid' | 'cancelled' | 'error' = 'loading';
  reservation: Reservation | null = null;
  error = '';

  ngOnInit(): void {
    if (this.route.snapshot.paramMap.get('result') === 'cancel') {
      this.result = 'cancelled';
      return;
    }
    const sessionId = this.route.snapshot.queryParamMap.get('session_id');
    if (!sessionId) {
      this.result = 'error';
      this.error = 'The Stripe session ID is missing.';
      return;
    }
    this.service.confirmStripePayment(sessionId).subscribe({
      next: (reservation) => {
        this.reservation = reservation;
        this.result = 'paid';
      },
      error: (error: HttpErrorResponse) => {
        this.error =
          error.error?.error ?? 'We could not confirm the payment. Please contact the event team.';
        this.result = 'error';
      },
    });
  }
}
