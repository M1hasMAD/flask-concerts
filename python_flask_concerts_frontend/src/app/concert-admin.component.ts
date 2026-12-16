import { CommonModule } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnInit, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ConcertService } from './concert.service';
import { Concert, ConcertInput, Reservation, ReservationInput } from './concert.model';

@Component({
  selector: 'app-concert-admin',
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './concert-admin.component.html',
  styleUrl: './concert-admin.component.css',
})
export class ConcertAdminComponent implements OnInit {
  private readonly service = inject(ConcertService);

  concerts: Concert[] = [];
  reservations: Reservation[] = [];
  concertForm = this.emptyConcertForm();
  reservationForm = this.emptyReservationForm();
  selectedConcertId: number | null = null;
  selectedReservationId: number | null = null;
  message = '';
  error = '';

  ngOnInit(): void {
    this.loadData();
  }

  loadData(): void {
    this.service.getConcerts(true).subscribe({
      next: (concerts) => {
        this.concerts = concerts;
        if (!this.reservationForm.concertId && concerts.length) {
          this.reservationForm.concertId = concerts[0].id;
        }
      },
      error: () => (this.error = 'Could not load concerts.'),
    });
    this.service.getReservations().subscribe({
      next: (reservations) => (this.reservations = reservations),
      error: () => (this.error = 'Could not load reservations.'),
    });
  }

  editConcert(concert: Concert): void {
    this.selectedConcertId = concert.id;
    this.concertForm = {
      title: concert.title,
      artist: concert.artist,
      genre: concert.genre,
      venue: concert.venue,
      eventDate: concert.eventDate.slice(0, 16),
      description: concert.description,
      price: concert.price,
    };
    this.clearNotice();
  }

  cancelConcertEdit(): void {
    this.selectedConcertId = null;
    this.concertForm = this.emptyConcertForm();
  }

  saveConcert(): void {
    this.clearNotice();
    const form: ConcertInput = {
      ...this.concertForm,
      title: this.concertForm.title.trim(),
      artist: this.concertForm.artist.trim(),
      genre: this.concertForm.genre.trim(),
      venue: this.concertForm.venue.trim(),
      description: this.concertForm.description.trim(),
    };
    this.service.saveConcert(form, this.selectedConcertId ?? undefined).subscribe({
      next: (concert) => {
        this.message = `${concert.title} saved successfully.`;
        this.cancelConcertEdit();
        this.loadData();
      },
      error: (error: HttpErrorResponse) => this.showError(error, 'Could not save this concert.'),
    });
  }

  deleteConcert(concert: Concert): void {
    if (!window.confirm(`Delete "${concert.title}" and all its reservations?`)) {
      return;
    }
    this.clearNotice();
    this.service.deleteConcert(concert.id).subscribe({
      next: () => {
        this.message = `${concert.title} and its reservations were deleted.`;
        this.loadData();
      },
      error: () => (this.error = 'Could not delete this concert.'),
    });
  }

  editReservation(reservation: Reservation): void {
    this.selectedReservationId = reservation.id;
    this.reservationForm = {
      concertId: reservation.concertId,
      firstName: reservation.firstName,
      lastName: reservation.lastName,
      email: reservation.email,
      phone: reservation.phone,
      ticketType: reservation.ticketType,
      quantity: reservation.quantity,
      specialRequests: reservation.specialRequests,
    };
    this.clearNotice();
  }

  cancelReservationEdit(): void {
    this.selectedReservationId = null;
    this.reservationForm = this.emptyReservationForm();
    if (this.concerts.length) {
      this.reservationForm.concertId = this.concerts[0].id;
    }
  }

  saveReservation(): void {
    this.clearNotice();
    const form: ReservationInput = {
      ...this.reservationForm,
      firstName: this.reservationForm.firstName.trim(),
      lastName: this.reservationForm.lastName.trim(),
      email: this.reservationForm.email.trim(),
      phone: this.reservationForm.phone.trim(),
      specialRequests: this.reservationForm.specialRequests.trim(),
    };
    this.service.saveReservation(form, this.selectedReservationId ?? undefined).subscribe({
      next: (reservation) => {
        this.message = `Reservation #${reservation.id} saved successfully.`;
        this.cancelReservationEdit();
        this.loadData();
      },
      error: (error: HttpErrorResponse) =>
        this.showError(error, 'Could not save this reservation.'),
    });
  }

  deleteReservation(reservation: Reservation): void {
    if (!window.confirm(`Delete reservation #${reservation.id}?`)) {
      return;
    }
    this.clearNotice();
    this.service.deleteReservation(reservation.id).subscribe({
      next: () => {
        this.message = `Reservation #${reservation.id} was deleted.`;
        this.loadData();
      },
      error: () => (this.error = 'Could not delete this reservation.'),
    });
  }

  private showError(response: HttpErrorResponse, fallback: string): void {
    const errors = response.error?.errors;
    this.error = Array.isArray(errors) ? errors.join(' ') : fallback;
  }

  private clearNotice(): void {
    this.message = '';
    this.error = '';
  }

  private emptyConcertForm(): ConcertInput {
    return {
      title: '',
      artist: '',
      genre: '',
      venue: '',
      eventDate: '',
      description: '',
      price: 0,
    };
  }

  private emptyReservationForm(): ReservationInput {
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
