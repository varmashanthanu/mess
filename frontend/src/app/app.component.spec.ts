import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { AppComponent } from './app.component';
import { ThemeService } from './core/services/theme.service';

@Component({ standalone: true, template: '<h1>MESS dashboard</h1>' })
class DashboardPage {}

describe('AppComponent', () => {
  it('shows the active page through the root router outlet', async () => {
    await TestBed.configureTestingModule({
      imports: [AppComponent],
      providers: [
        provideRouter([{ path: 'dashboard', component: DashboardPage }]),
        { provide: ThemeService, useValue: {} },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(AppComponent);
    fixture.detectChanges();
    await TestBed.inject(Router).navigateByUrl('/dashboard');
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('h1')?.textContent).toBe('MESS dashboard');
  });
});
