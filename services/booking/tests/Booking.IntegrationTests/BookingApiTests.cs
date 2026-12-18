using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.DependencyInjection;
using WorkSpaceManager.BookingService.Data;
using WorkSpaceManager.Shared.Models;
using Xunit;

namespace WorkSpaceManager.BookingTests.Integration;

/// <summary>
/// Pruebas de integración: atraviesan el pipeline HTTP completo
/// (routing, autenticación, validación, controlador, servicio y EF Core).
/// </summary>
public sealed class BookingApiTests : IClassFixture<BookingApiFactory>
{
    private readonly BookingApiFactory _factory;

    public BookingApiTests(BookingApiFactory factory) => _factory = factory;

    [Fact]
    public async Task Health_endpoint_reports_healthy()
    {
        var client = _factory.CreateClient();

        var response = await client.GetAsync("/health");

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        Assert.Equal("Healthy", await response.Content.ReadAsStringAsync());
    }

    [Fact]
    public async Task Bookings_endpoint_requires_authentication()
    {
        var client = _factory.CreateClient();

        var response = await client.GetAsync($"/api/bookings/{Guid.NewGuid()}");

        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
    }

    [Fact]
    public async Task Authenticated_user_can_book_a_free_desk()
    {
        var tenantId = Guid.NewGuid();
        var userId = Guid.NewGuid();
        var deskId = await SeedDeskAsync(tenantId);

        var client = _factory.CreateClient();
        client.DefaultRequestHeaders.Add(TestAuthHandler.UserHeader, userId.ToString());
        client.DefaultRequestHeaders.Add(TestAuthHandler.TenantHeader, tenantId.ToString());

        var response = await client.PostAsJsonAsync("/api/bookings", new
        {
            deskId,
            bookingDate = DateTime.UtcNow.Date.AddDays(1),
            startTime = "09:00:00",
            endTime = "11:00:00",
            purpose = "Prueba de integración"
        });

        var body = await response.Content.ReadAsStringAsync();
        Assert.True(response.StatusCode == HttpStatusCode.OK, $"HTTP {(int)response.StatusCode}: {body}");

        using var json = JsonDocument.Parse(body);
        Assert.True(json.RootElement.GetProperty("success").GetBoolean());
        Assert.Equal("Confirmed", json.RootElement.GetProperty("data").GetProperty("status").GetString());
    }

    private async Task<Guid> SeedDeskAsync(Guid tenantId)
    {
        using var scope = _factory.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<BookingDbContext>();

        var desk = new Desk
        {
            TenantId = tenantId,
            FloorId = Guid.NewGuid(),
            DeskNumber = "INT-01",
            IsAvailable = true
        };

        db.Desks.Add(desk);
        await db.SaveChangesAsync();
        return desk.Id;
    }
}
