export interface Concert {
  id: number;
  title: string;
  artist: string;
  genre: string;
  venue: string;
  eventDate: string;
  description: string;
  price: number;
  isUpcoming: boolean;
  likesCount?: number;
  liked?: boolean;
}

export interface ConcertInput {
  title: string;
  artist: string;
  genre: string;
  venue: string;
  eventDate: string;
  description: string;
  price: number;
}

export interface Reservation {
  id: number;
  concertId: number;
  concertTitle: string;
  firstName: string;
  lastName: string;
  email: string;
  phone: string;
  ticketType: 'General' | 'VIP';
  quantity: number;
  specialRequests: string;
  createdAt: string;
  paymentStatus: 'pending' | 'paid' | 'manual' | 'failed';
}

export interface ReservationInput {
  concertId: number;
  firstName: string;
  lastName: string;
  email: string;
  phone: string;
  ticketType: 'General' | 'VIP';
  quantity: number;
  specialRequests: string;
}

export interface ConcertFeedPage {
  items: Concert[];
  page: number;
  pageSize: number;
  total: number;
  hasMore: boolean;
}

export interface ConcertComment {
  id: number;
  concertId: number;
  displayName: string;
  content: string;
  createdAt: string;
}

export interface ConcertCommentInput {
  displayName: string;
  content: string;
}

export interface StripeCheckout {
  checkoutUrl: string;
  amountTotal: number;
  currency: string;
}
