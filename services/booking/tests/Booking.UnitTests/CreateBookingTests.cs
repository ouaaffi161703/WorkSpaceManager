using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using WorkSpaceManager.BookingService.Data;
using WorkSpaceManager.Shared.DTOs;
using WorkSpaceManager.Shared.Models;
using Xunit;
using BookingServiceImpl = WorkSpaceManager.BookingService.Services.BookingService;

namespace WorkSpaceManager.BookingTests.Unit;

/// <summary>
/// Pruebas unitarias de las reglas de negocio de CreateBookingAsync.
/// Cada prueba usa una base de datos en memoria propia, así que no dependen
/// de SQL Server ni de otros servicios.
/// </summary>
public sealed class CreateBookingTests : IDisposable
{
    private static readonly Guid TenantId = Guid.NewGuid();
    private static readonly Guid UserId = Guid.NewGuid();

    private readonly BookingDbContext _db;
    private readonly BookingServiceImpl _service;

    public CreateBookingTests()
    {
        var options = new DbContextOptionsBuilder<BookingDbContext>()
            .UseInMemoryDatabase($"booking-unit-{Guid.NewGuid()}")
            .Options;

        _db = new BookingDbContext(options);
        _service = new BookingServiceImpl(_db, NullLogger<BookingServiceImpl>.Instance);
    }

    public void Dispose() => _db.Dispose();

    private static CreateBookingRequest NewRequest(Guid? deskId = null, Guid? meetingRoomId = null, int startHour = 9, int endHour = 11) => new()
    {
        DeskId = deskId,
        MeetingRoomId = meetingRoomId,
        BookingDate = DateTime.UtcNow.Date.AddDays(1),
        StartTime = TimeSpan.FromHours(startHour),
        EndTime = TimeSpan.FromHours(endHour),
        Purpose = "Prueba unitaria"
    };

    private async Task<Desk> SeedDeskAsync(bool isAvailable = true)
    {
        var desk = new Desk
        {
            TenantId = TenantId,
            FloorId = Guid.NewGuid(),
            DeskNumber = "D-101",
            IsAvailable = isAvailable
        };

        _db.Desks.Add(desk);
        await _db.SaveChangesAsync();
        return desk;
    }

    [Fact]
    public async Task Rejects_request_without_desk_or_meeting_room()
    {
        var result = await _service.CreateBookingAsync(UserId, TenantId, NewRequest());

        Assert.False(result.Success);
        Assert.Equal("Either DeskId or MeetingRoomId must be provided", result.Message);
    }

    [Fact]
    public async Task Rejects_request_with_desk_and_meeting_room_at_once()
    {
        var result = await _service.CreateBookingAsync(UserId, TenantId, NewRequest(Guid.NewGuid(), Guid.NewGuid()));

        Assert.False(result.Success);
        Assert.Equal("Cannot book both desk and meeting room", result.Message);
    }

    [Theory]
    [InlineData(11, 9)]
    [InlineData(10, 10)]
    public async Task Rejects_end_time_not_after_start_time(int startHour, int endHour)
    {
        var result = await _service.CreateBookingAsync(UserId, TenantId, NewRequest(Guid.NewGuid(), startHour: startHour, endHour: endHour));

        Assert.False(result.Success);
        Assert.Equal("End time must be after start time", result.Message);
    }

    [Fact]
    public async Task Rejects_unknown_desk()
    {
        var result = await _service.CreateBookingAsync(UserId, TenantId, NewRequest(Guid.NewGuid()));

        Assert.False(result.Success);
        Assert.Equal("Desk not found", result.Message);
    }

    [Fact]
    public async Task Rejects_desk_that_is_not_available()
    {
        var desk = await SeedDeskAsync(isAvailable: false);

        var result = await _service.CreateBookingAsync(UserId, TenantId, NewRequest(desk.Id));

        Assert.False(result.Success);
        Assert.Equal("Desk is not available", result.Message);
    }

    [Fact]
    public async Task Creates_confirmed_booking_for_free_desk()
    {
        var desk = await SeedDeskAsync();

        var result = await _service.CreateBookingAsync(UserId, TenantId, NewRequest(desk.Id));

        Assert.True(result.Success, result.Message);
        Assert.NotNull(result.Data);
        Assert.Equal(BookingStatus.Confirmed, result.Data!.Status);
        Assert.Equal(1, await _db.Bookings.CountAsync());
    }

    [Fact]
    public async Task Rejects_overlapping_booking_for_same_desk()
    {
        var desk = await SeedDeskAsync();
        var first = await _service.CreateBookingAsync(UserId, TenantId, NewRequest(desk.Id, startHour: 9, endHour: 11));
        Assert.True(first.Success, first.Message);

        var overlapping = await _service.CreateBookingAsync(Guid.NewGuid(), TenantId, NewRequest(desk.Id, startHour: 10, endHour: 12));

        Assert.False(overlapping.Success);
        Assert.Equal("Resource is already booked for the selected time slot", overlapping.Message);
    }

    [Fact]
    public async Task Allows_consecutive_bookings_for_same_desk()
    {
        var desk = await SeedDeskAsync();
        await _service.CreateBookingAsync(UserId, TenantId, NewRequest(desk.Id, startHour: 9, endHour: 11));

        var next = await _service.CreateBookingAsync(Guid.NewGuid(), TenantId, NewRequest(desk.Id, startHour: 11, endHour: 13));

        Assert.True(next.Success, next.Message);
    }
}
