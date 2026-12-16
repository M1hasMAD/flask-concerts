import { Routes } from '@angular/router';
import { ConcertListComponent } from './concert-list.component';
import { ConcertDetailsComponent } from './concert-details.component';
import { ConcertAdminComponent } from './concert-admin.component';
import { ConcertReservationsComponent } from './concert-reservations.component';
import { PaymentResultComponent } from './payment-result.component';

export const routes: Routes = [
  { path: '', component: ConcertListComponent, title: 'Live concerts | Tickets' },
  { path: 'concerts/:id', component: ConcertDetailsComponent, title: 'Concert details | Tickets' },
  { path: 'payment/:result', component: PaymentResultComponent, title: 'Payment status | Tickets' },
  { path: 'admin/concerts', component: ConcertAdminComponent, title: 'Manage concerts and tickets' },
  { path: 'admin/concerts/:id/reservations', component: ConcertReservationsComponent, title: 'Concert reservations' },
  { path: '**', redirectTo: '' },
];
