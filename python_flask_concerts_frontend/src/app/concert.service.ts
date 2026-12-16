import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import {
  Concert,
  ConcertComment,
  ConcertCommentInput,
  ConcertFeedPage,
  ConcertInput,
  Reservation,
  ReservationInput,
  StripeCheckout,
} from './concert.model';

@Injectable({ providedIn: 'root' })
export class ConcertService {
  private readonly http = inject(HttpClient);

  getConcerts(includePast = false): Observable<Concert[]> {
    const params = includePast ? new HttpParams().set('includePast', 'true') : undefined;
    return this.http.get<Concert[]>('/api/concerts', { params });
  }

  getConcert(id: number): Observable<Concert> {
    return this.http.get<Concert>(`/api/concerts/${id}`);
  }

  getConcertFeed(search: string, page: number, clientId: string): Observable<ConcertFeedPage> {
    const params = new HttpParams()
      .set('q', search)
      .set('page', page)
      .set('pageSize', 6)
      .set('clientId', clientId);
    return this.http.get<ConcertFeedPage>('/api/concerts/feed', { params });
  }

  setConcertLike(id: number, clientId: string, liked: boolean): Observable<{ likesCount: number; liked: boolean }> {
    const url = `/api/concerts/${id}/likes`;
    const body = { clientId };
    return liked
      ? this.http.post<{ likesCount: number; liked: boolean }>(url, body)
      : this.http.delete<{ likesCount: number; liked: boolean }>(url, { body });
  }

  getConcertComments(id: number): Observable<ConcertComment[]> {
    return this.http.get<ConcertComment[]>(`/api/concerts/${id}/comments`);
  }

  createConcertComment(id: number, comment: ConcertCommentInput): Observable<ConcertComment> {
    return this.http.post<ConcertComment>(`/api/concerts/${id}/comments`, comment);
  }

  saveConcert(concert: ConcertInput, id?: number): Observable<Concert> {
    return id
      ? this.http.put<Concert>(`/api/concerts/${id}`, concert)
      : this.http.post<Concert>('/api/concerts', concert);
  }

  deleteConcert(id: number): Observable<void> {
    return this.http.delete<void>(`/api/concerts/${id}`);
  }

  getReservations(concertId?: number): Observable<Reservation[]> {
    const params = concertId ? new HttpParams().set('concertId', concertId) : undefined;
    return this.http.get<Reservation[]>('/api/reservations', { params });
  }

  saveReservation(reservation: ReservationInput, id?: number): Observable<Reservation> {
    return id
      ? this.http.put<Reservation>(`/api/reservations/${id}`, reservation)
      : this.http.post<Reservation>('/api/reservations', reservation);
  }

  createStripeCheckout(reservation: ReservationInput): Observable<StripeCheckout> {
    return this.http.post<StripeCheckout>('/api/payments/stripe/checkout', reservation);
  }

  confirmStripePayment(sessionId: string): Observable<Reservation> {
    return this.http.post<Reservation>('/api/payments/stripe/confirm', { sessionId });
  }

  deleteReservation(id: number): Observable<void> {
    return this.http.delete<void>(`/api/reservations/${id}`);
  }
}
