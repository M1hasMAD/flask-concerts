import { CommonModule } from '@angular/common';
import { Component, ElementRef, OnDestroy, OnInit, AfterViewInit, ViewChild, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { Subject, Subscription, debounceTime } from 'rxjs';
import { ConcertService } from './concert.service';
import { Concert } from './concert.model';

@Component({
  selector: 'app-concert-list',
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './concert-list.component.html',
  styleUrl: './concert-list.component.css',
})
export class ConcertListComponent implements OnInit, AfterViewInit, OnDestroy {
  private readonly service = inject(ConcertService);
  private readonly clientId = this.getClientId();
  private readonly searchChanges = new Subject<string>();
  private searchSubscription?: Subscription;
  private observer?: IntersectionObserver;
  private requestVersion = 0;
  private searchPending = false;
  private currentPage = 0;
  private hasMore = true;
  private readonly pendingLikes = new Set<number>();

  @ViewChild('loadMoreSentinel') private sentinel?: ElementRef<HTMLDivElement>;

  concerts: Concert[] = [];
  searchTerm = '';
  totalConcerts = 0;
  loading = true;
  loadingMore = false;
  error = '';
  likeError = '';

  ngOnInit(): void {
    this.searchSubscription = this.searchChanges
      .pipe(debounceTime(250))
      .subscribe((search) => {
        this.searchPending = false;
        this.loadPage(1, search, this.requestVersion);
      });
    this.loadPage(1, '', this.requestVersion);
  }

  ngAfterViewInit(): void {
    if (typeof IntersectionObserver === 'undefined' || !this.sentinel) {
      return;
    }
    this.observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          this.loadNextPage();
        }
      },
      { rootMargin: '250px' },
    );
    this.observer.observe(this.sentinel.nativeElement);
  }

  ngOnDestroy(): void {
    this.searchSubscription?.unsubscribe();
    this.observer?.disconnect();
    this.searchChanges.complete();
  }

  updateSearch(search: string): void {
    if (search === this.searchTerm) {
      return;
    }
    this.searchTerm = search;
    this.requestVersion += 1;
    this.currentPage = 0;
    this.hasMore = true;
    this.totalConcerts = 0;
    this.concerts = [];
    this.loading = true;
    this.loadingMore = false;
    this.error = '';
    this.searchPending = true;
    this.searchChanges.next(search);
  }

  loadNextPage(): void {
    if (this.loading || this.searchPending || !this.hasMore) {
      return;
    }
    this.loadPage(this.currentPage + 1, this.searchTerm, this.requestVersion);
  }

  toggleLike(concert: Concert): void {
    if (this.pendingLikes.has(concert.id)) {
      return;
    }
    const liked = !concert.liked;
    this.pendingLikes.add(concert.id);
    this.service.setConcertLike(concert.id, this.clientId, liked).subscribe({
      next: (result) => {
        concert.liked = result.liked;
        concert.likesCount = result.likesCount;
        this.pendingLikes.delete(concert.id);
      },
      error: () => {
        this.likeError = 'Could not update your like. Please try again.';
        this.pendingLikes.delete(concert.id);
      },
    });
  }

  isLikePending(concertId: number): boolean {
    return this.pendingLikes.has(concertId);
  }

  private loadPage(page: number, search: string, version: number): void {
    this.loading = page === 1;
    this.loadingMore = page > 1;
    this.service.getConcertFeed(search, page, this.clientId).subscribe({
      next: (result) => {
        if (version !== this.requestVersion) {
          return;
        }
        this.concerts = page === 1 ? result.items : [...this.concerts, ...result.items];
        this.currentPage = result.page;
        this.totalConcerts = result.total;
        this.hasMore = result.hasMore;
        this.error = '';
        this.loading = false;
        this.loadingMore = false;
        if (this.hasMore && this.sentinel && this.observer) {
          this.observer.unobserve(this.sentinel.nativeElement);
          this.observer.observe(this.sentinel.nativeElement);
        }
      },
      error: () => {
        if (version !== this.requestVersion) {
          return;
        }
        this.error = 'Could not load concerts. Please check that the backend is running.';
        this.loading = false;
        this.loadingMore = false;
      },
    });
  }

  private getClientId(): string {
    const storageKey = 'lives-stage-client-id';
    let clientId = localStorage.getItem(storageKey);
    if (!clientId) {
      clientId = crypto.randomUUID();
      localStorage.setItem(storageKey, clientId);
    }
    return clientId;
  }
}
