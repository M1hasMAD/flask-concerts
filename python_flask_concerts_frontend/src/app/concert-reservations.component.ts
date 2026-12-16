import { CommonModule } from '@angular/common';
import { Component, OnInit, inject } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { forkJoin } from 'rxjs';
import { ConcertService } from './concert.service';
import { Concert, Reservation } from './concert.model';

@Component({
  selector: 'app-concert-reservations',
  imports: [CommonModule, RouterLink],
  templateUrl: './concert-reservations.component.html',
  styleUrl: './concert-reservations.component.css',
})
export class ConcertReservationsComponent implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly service = inject(ConcertService);

  concert: Concert | null = null;
  reservations: Reservation[] = [];
  loading = true;
  error = '';

  ngOnInit(): void {
    const concertId = Number(this.route.snapshot.paramMap.get('id'));
    if (!Number.isInteger(concertId) || concertId < 1) {
      this.error = 'Concert not found.';
      this.loading = false;
      return;
    }
    forkJoin({
      concert: this.service.getConcert(concertId),
      reservations: this.service.getReservations(concertId),
    }).subscribe({
      next: (result) => {
        this.concert = result.concert;
        this.reservations = result.reservations;
        this.loading = false;
      },
      error: () => {
        this.error = 'Could not load reservations for this concert.';
        this.loading = false;
      },
    });
  }
}
