# syntax=docker/dockerfile:1
# Imagen del servicio identity. Se construye desde la raíz del repositorio:
#   docker build -f services/identity/Dockerfile -t wsm-identity .

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY Directory.Build.props ./
COPY shared/ shared/
COPY services/identity/src/ services/identity/src/
RUN dotnet restore services/identity/src/IdentityService.csproj
RUN dotnet publish services/identity/src/IdentityService.csproj -c Release -o /app/publish --no-restore /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS runtime
WORKDIR /app
ENV ASPNETCORE_HTTP_PORTS=8080
EXPOSE 8080
COPY --from=build /app/publish .
# Usuario sin privilegios incluido en las imágenes oficiales de .NET 8
USER app
ENTRYPOINT ["dotnet", "WorkSpaceManager.IdentityService.dll"]
