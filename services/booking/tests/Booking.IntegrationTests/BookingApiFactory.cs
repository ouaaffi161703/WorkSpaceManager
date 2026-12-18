using System.Security.Claims;
using System.Text.Encodings.Web;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.AspNetCore.TestHost;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace WorkSpaceManager.BookingTests.Integration;

/// <summary>
/// Arranca la API real del servicio de reservas en memoria (TestServer) con:
/// - base de datos EF Core InMemory (Database:Provider=InMemory), sin SQL Server;
/// - un esquema de autenticación de pruebas en lugar de Keycloak.
/// </summary>
public sealed class BookingApiFactory : WebApplicationFactory<Program>
{
    public BookingApiFactory()
    {
        // Program.cs lee esta configuración al arrancar, por eso se pasa como
        // variables de entorno antes de crear el host.
        Environment.SetEnvironmentVariable("Database__Provider", "InMemory");
        Environment.SetEnvironmentVariable("Keycloak__Authority", "http://localhost:8080");
        Environment.SetEnvironmentVariable("Keycloak__Realm", "test-realm");
        Environment.SetEnvironmentVariable("Keycloak__Audience", "workspace-manager-api");
    }

    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.UseEnvironment("Testing");

        builder.ConfigureTestServices(services =>
        {
            services.AddAuthentication(options =>
                {
                    options.DefaultAuthenticateScheme = TestAuthHandler.SchemeName;
                    options.DefaultChallengeScheme = TestAuthHandler.SchemeName;
                })
                .AddScheme<AuthenticationSchemeOptions, TestAuthHandler>(TestAuthHandler.SchemeName, _ => { });
        });
    }
}

/// <summary>
/// Autentica la petición solo si lleva las cabeceras X-Test-User y X-Test-Tenant.
/// Sin ellas devuelve NoResult y la API responde 401, igual que sin token JWT.
/// </summary>
public sealed class TestAuthHandler : AuthenticationHandler<AuthenticationSchemeOptions>
{
    public const string SchemeName = "Test";
    public const string UserHeader = "X-Test-User";
    public const string TenantHeader = "X-Test-Tenant";

    public TestAuthHandler(IOptionsMonitor<AuthenticationSchemeOptions> options, ILoggerFactory logger, UrlEncoder encoder)
        : base(options, logger, encoder)
    {
    }

    protected override Task<AuthenticateResult> HandleAuthenticateAsync()
    {
        if (!Request.Headers.TryGetValue(UserHeader, out var userId) ||
            !Request.Headers.TryGetValue(TenantHeader, out var tenantId))
        {
            return Task.FromResult(AuthenticateResult.NoResult());
        }

        var claims = new[]
        {
            new Claim(ClaimTypes.NameIdentifier, userId.ToString()),
            new Claim("sub", userId.ToString()),
            new Claim("tenant_id", tenantId.ToString())
        };

        var identity = new ClaimsIdentity(claims, SchemeName);
        var ticket = new AuthenticationTicket(new ClaimsPrincipal(identity), SchemeName);
        return Task.FromResult(AuthenticateResult.Success(ticket));
    }
}
